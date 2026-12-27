---
name: structure-pytorch-training-code
description: Organise a PyTorch training codebase so runs resume exactly, evaluate correctly and stay testable, covering step layout, checkpoint contents, seeding, compile and gradient accumulation. Use when a notebook becomes a project, when resuming changes the loss curve, when state_dict keys start with _orig_mod or module, or when evaluation numbers depend on batch size. Not for multi-GPU sharding; see scale-training-with-ddp-and-fsdp.
license: MIT
metadata:
  subcategory: training
  technologies: pytorch
  stage: implement
  level: mid
  environment: any
  tools: python, pytorch
  outputs: training entry point, checkpoint format, resume test, smoke test
  related: scale-training-with-ddp-and-fsdp, train-with-mixed-precision, debug-neural-network-training, track-ml-experiments, structure-jax-training-code
  version: '1.0'
  provenance: original
---

# Structure PyTorch training code

End state: `train(config)` can be killed at any step and resumed to the same curve, and the model, data and loop can each be tested without the others.

## Workflow

1. **Separate four parts**: a config object (serialisable, no code in it), `build_model(cfg)`, `build_loaders(cfg)`, and a loop that knows nothing about the task. The loss lives in a `training_step(model, batch) -> dict` function.
2. **Count in optimiser steps**, never in epochs. Schedules, logging, evaluation and checkpoints all key off one integer, which survives changes of batch size and data size.
3. **Checkpoint everything that has state**: model, optimiser, scheduler, gradient scaler, step, RNG states, sampler position, config, commit hash. Write to a temporary name in the same directory, then `os.replace`.
4. **Keep the original module for saving and compile a second handle:**

   ```python
   model = build_model(cfg).to(device)
   step_model = torch.compile(model)
   optimizer = torch.optim.AdamW(model.parameters(), lr=cfg.lr)

   for micro, batch in enumerate(micro_batches, start=1):
       loss = training_step(step_model, batch)["loss"] / cfg.accumulate
       loss.backward()
       if micro % cfg.accumulate == 0:
           norm = torch.nn.utils.clip_grad_norm_(model.parameters(), cfg.max_norm)
           optimizer.step()
           scheduler.step()
           optimizer.zero_grad()
   ```

5. **Write evaluation as sum and count**, never as a mean of batch means. The last short batch otherwise gets too much weight, and results shift with batch size.
6. **Add a smoke configuration**: tiny model, 20 steps, CPU, all code paths including save, load and evaluate. Run it on every commit.

## Pitfalls

- **`torch.compile(model).state_dict()` has keys prefixed `_orig_mod.`**, and DDP adds `module.`. Save from the unwrapped module, as above, or use `model.compile()`, which works in place.
- **Resume bump.** The usual reasons, in order: optimiser moments not restored, scheduler rebuilt from step 0, data order restarted so early samples repeat, and dropout RNG not restored.
- **`torch.load` defaults to `weights_only=True` since 2.6**, so arbitrary Python objects in a checkpoint fail to load. Store plain tensors, numbers and dicts. Do not switch the flag off for files you did not produce.
- **Recompilation storms.** Varying shapes trigger new compiles; after `recompile_limit` (8 by default) that code silently runs eagerly. Watch `TORCH_LOGS=recompiles`, then pad to a few bucket sizes.
- **Unequal token counts under accumulation.** Averaging per micro-batch weights short sequences more. Divide the summed loss by the total number of target tokens across the whole step.
- **`loss.item()` on every step** forces the CPU to wait for the GPU. Accumulate detached tensors and read them at logging intervals.
- **Validation without `model.eval()`** uses batch statistics; forgetting `model.train()` afterwards turns off dropout for the rest of the run.

## Verify

- Train 200 steps; separately train 100, kill, resume for 100. Losses match exactly on CPU, or to a stated tolerance on GPU with deterministic algorithms enabled.
- Evaluation at batch sizes 1, 7 and 64 returns the same metric.
- The saved checkpoint loads into a freshly built model with `strict=True` in a process that never imports the training module.

## References

- [PyTorch: reproducibility](https://docs.pytorch.org/docs/stable/notes/randomness.html)
- [PyTorch: torch.compile](https://docs.pytorch.org/docs/stable/generated/torch.compile.html)
- [PyTorch: saving and loading models](https://docs.pytorch.org/tutorials/beginner/saving_loading_models.html)
