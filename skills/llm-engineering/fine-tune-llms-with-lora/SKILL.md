---
name: fine-tune-llms-with-lora
description: Fine-tune an open-weight language model with LoRA or QLoRA, from deciding whether tuning is warranted through data format, masking, hyperparameters, merging and serving parity. Use when prompting has plateaued on format or style, when loss falls but outputs do not improve, when a tuned model never stops generating, or when it works in the notebook but not once served. Not for adding facts that change; see build-retrieval-augmented-generation.
license: MIT
metadata:
  subcategory: operations
  technologies: trl, peft, transformers
  stage: implement
  level: senior
  environment: gpu
  tools: python
  outputs: adapter, training config, held-out comparison with the base model
  related: serve-open-models-with-vllm, build-llm-evaluation-suites, distill-models, split-data-for-honest-evaluation, train-with-mixed-precision
  version: '1.0'
  provenance: original
---

# Fine-tune LLMs with LoRA

## Workflow

1. **Establish the gap.** Score the base model with a strong prompt and examples on a held-out set. Tuning suits consistent format, tone, a narrow skill, or shrinking a long prompt. It is a poor way to teach facts.
2. **Split before cleaning**, grouped by customer, document or template so near-copies cannot straddle the split.
3. **Render ten examples through the tokenizer's chat template and read them**, special tokens included. Most failed runs are visible here.
4. **Measure token lengths**, then set `max_length`. TRL's default is 1024 and it keeps the *start*, so long examples lose their answers and the end-of-turn token.
5. **Overfit 20 examples** first. If the model cannot memorise them, the pipeline is broken.
6. **Train, evaluating on generated outputs**, not only loss. Keep the checkpoint that wins on the task metric.
7. **Test the artefact you will serve**, merged or adapter, in the real server.

```python
from peft import LoraConfig
from trl import SFTConfig, SFTTrainer

trainer = SFTTrainer(
    model=MODEL_ID,
    train_dataset=train_ds,  # rows with a "messages" list
    eval_dataset=eval_ds,
    peft_config=LoraConfig(r=16, lora_alpha=32, target_modules="all-linear", task_type="CAUSAL_LM"),
    args=SFTConfig(
        output_dir="out",
        max_length=4096,
        learning_rate=2e-4,
        assistant_only_loss=True,
        per_device_train_batch_size=4,
        eval_strategy="steps",
    ),
)
trainer.train()
```

## Decisions

- **Rank**: 16 for narrow format or style work. Published experiments found much larger ranks (256) were needed to match full fine-tuning on big supervised sets, while reinforcement learning matched at 1-32.
- **Targets**: every linear layer. Attention-only trails even at equal parameter count.
- **Learning rate**: about ten times the full fine-tuning rate, so 2e-4 where you would have used 2e-5.
- **QLoRA** (4-bit NF4 base) when the 16-bit base does not fit. It saves memory, not time.

## Pitfalls

- **Changing `r` alone changes the update's strength**, because scaling is `alpha / r`. Move both, or compare runs unfairly.
- **Loss on user turns.** `assistant_only_loss` is off by default, and it needs `{% generation %}` markers in the chat template. TRL patches known families; for others, confirm the mask.
- **Runaway generation** usually means the end-of-turn token was truncated, masked out, or is not a stop token in the server.
- **`merge_and_unload()` returns the merged model.** Ignoring the return value saves the wrong thing.
- **Merging into the 4-bit base** adds rounding error. Reload the base in 16-bit, attach the adapter, then merge.
- **`Attempting to unscale FP16 gradients`** means trainable weights are in fp16 under mixed precision. Recent PEFT promotes adapter weights to fp32 unless `autocast_adapter_dtype=False`; look for that flag or an old version.
- **New special tokens never learned**, since embeddings are frozen. List them in `trainable_token_indices`.

## Verify

- Decode the labels of one batch with ignored positions removed: only assistant text and its terminator remain.
- The tuned model beats the best-prompted base on held-out cases by more than run-to-run noise.
- A general-ability sample outside the task shows no unacceptable loss.
- Greedy outputs from the server match the training-side model on 20 prompts, using an identical template.

## References

- [TRL SFT trainer](https://huggingface.co/docs/trl/sft_trainer)
- [LoRA Without Regret, TRL reproduction](https://huggingface.co/docs/trl/lora_without_regret)
- [PEFT troubleshooting](https://huggingface.co/docs/peft/developer_guides/troubleshooting)
- [QLoRA paper](https://arxiv.org/abs/2305.14314)
