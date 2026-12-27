---
name: train-transfer-learning-models
description: Adapt pretrained vision, text or audio backbones to a small dataset through a frozen probe, staged unfreezing, layer-wise learning rates and matching preprocessing. Use when there are hundreds to thousands of labelled examples, when fine-tuning is worse than a linear probe, when a frozen backbone's accuracy still drifts, or when loss jumps after unfreezing. Not for LLM adapters; see fine-tune-llms-with-lora.
license: MIT
metadata:
  subcategory: modeling
  technologies: pytorch, timm
  stage: implement
  level: mid
  environment: gpu
  tools: python, pytorch
  outputs: linear-probe baseline, fine-tuned model, layer policy, preprocessing config
  related: fine-tune-llms-with-lora, train-image-classifiers, use-foundation-vision-models, debug-neural-network-training, distill-models
  version: '1.0'
  provenance: original
---

# Train transfer learning models

End state: a fine-tuned model that beats a linear probe on the same frozen features, with the preprocessing stored next to the weights.

## Workflow

1. **Load the backbone's own preprocessing.** Mean, standard deviation, interpolation, crop and tokenizer belong to the weights. Wrong normalisation does not fail, it quietly costs accuracy.

   ```python
   import timm

   model = timm.create_model(BACKBONE, pretrained=True, num_classes=n_classes)
   cfg = timm.data.resolve_model_data_config(model)
   eval_tf = timm.data.create_transform(**cfg, is_training=False)
   ```

2. **Fit a linear probe on cached features.** Extract once, then try logistic regression with several strengths. It takes minutes and settles whether this backbone suits the domain. Compare three backbones here, not after fine-tuning.
3. **Train the new head alone** until validation loss flattens. A random head sends large gradients that damage pretrained layers.
4. **Unfreeze with a much lower rate**: start at a tenth to a hundredth of the head's rate, with warm-up.
5. **Decay the rate by depth**, about 0.65-0.9 per block for transformers, so early layers barely move. `timm.optim.param_groups_layer_decay` builds the groups.
6. **Compare with the probe on the same split over three seeds.** If fine-tuning loses, ship the probe.

## Decisions

| Data and domain | Policy |
|---|---|
| Few hundred examples, similar domain | Probe only |
| Thousands, similar domain | Head, then the last blocks |
| Thousands, distant domain (X-ray, satellite) | Full fine-tune with depth decay; consider a domain-specific backbone |
| Plentiful unlabelled domain data | Continue self-supervised pretraining first, then fine-tune |
| Must keep old classes | Rehearse old examples; a plain fine-tune forgets |

## Pitfalls

- **`requires_grad=False` does not freeze BatchNorm.** Running mean and variance update in every training-mode forward pass. Call `.eval()` on those modules, and again after each `model.train()`, which switches them back.
- **Weight decay pulls towards zero, not towards the pretrained weights.** With very small sets, lower it or penalise distance from the starting point.
- **Optimiser built before unfreezing.** Parameters filtered out at construction are never updated. Add a parameter group when you unfreeze.
- **Out-of-distribution performance can fall while validation rises.** Full fine-tuning distorts features that a probe preserves. Test on a shifted set; probing first, then fine-tuning, reduces the damage.
- **The pretraining corpus may contain your test images.** Public benchmarks are suspect; collect a fresh evaluation set.
- **Small-batch BatchNorm** estimates are noisy. Below roughly 16 per device, keep the pretrained statistics.

## Verify

- Hash the frozen parameters *and buffers* before and after an epoch: identical.
- An example processed by the training-side evaluation transform and by the serving code gives the same tensor.
- Learning curve at 25, 50 and 100% of the data shows whether further labels or a better backbone is the next purchase.

## References

- [PyTorch: transfer learning tutorial](https://docs.pytorch.org/tutorials/beginner/transfer_learning_tutorial.html)
- [Kumar et al.: Fine-tuning can distort pretrained features](https://arxiv.org/abs/2202.10054)
- [timm: feature extraction and model loading](https://huggingface.co/docs/timm/feature_extraction)
