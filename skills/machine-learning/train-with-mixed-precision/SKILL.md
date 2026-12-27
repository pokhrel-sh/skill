---
name: train-with-mixed-precision
description: Enable bfloat16 or float16 training safely with autocast, loss scaling, correct clipping order and float32 islands, and prove quality is unchanged. Use when enabling AMP, when loss becomes NaN only under float16, when the gradient scale keeps shrinking, or when unscale_ raises "has already been called". Not for shrinking a finished model for inference; see quantize-neural-networks.
license: MIT
metadata:
  subcategory: training
  technologies: pytorch, cuda
  stage: optimize
  level: mid
  environment: gpu
  tools: python, pytorch
  outputs: AMP training step, precision comparison, list of float32 regions
  related: fix-gpu-underutilization-in-training, debug-neural-network-training, scale-training-with-ddp-and-fsdp, quantize-neural-networks, ensure-numerical-stability
  version: '1.0'
  provenance: original
---

# Train with mixed precision

End state: higher throughput or lower memory at the same final metric across seeds, with the numerically delicate parts explicitly kept in float32.

## Workflow

1. **Choose the format by hardware.** Prefer bfloat16 when `torch.cuda.is_bf16_supported()` is true and the GPU is Ampere or later: it has float32's range and needs no scaler. float16 tops out at 65,504 and its smallest normal value is about 6e-5, so it needs one.
2. **Keep parameters and optimiser state in float32.** Do not call `model.half()` or `.bfloat16()` together with autocast. Small updates vanish: near 1.0, bfloat16 steps are about 0.008.
3. **Wrap the forward pass and loss only.** The backward pass reuses the forward's types by itself.
4. **For float16, follow this order exactly:**

   ```python
   scaler = torch.amp.GradScaler("cuda")

   for i, (x, y) in enumerate(loader, start=1):
       with torch.autocast("cuda", dtype=torch.float16):
           loss = criterion(model(x), y) / accumulate
       scaler.scale(loss).backward()
       if i % accumulate == 0:
           scaler.unscale_(optimizer)
           torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm)
           scaler.step(optimizer)
           scaler.update()
           optimizer.zero_grad()
   ```

5. **Mark float32 regions** with `torch.autocast("cuda", enabled=False)` and cast the inputs with `.float()`: custom losses, `exp`, variance, distance matrices, physics terms.
6. **Allow TF32 for the remaining float32 matmuls** with `torch.set_float32_matmul_precision("high")`; the default is `"highest"`. Skip it for work that needs full precision.
7. **Compare against a float32 run** at the same steps before adopting it.

## Diagnosing NaN

| Observation | Meaning |
|---|---|
| Scale halves a few times early, then settles | Normal calibration from the initial 65,536 |
| Scale decays towards zero | A real NaN or infinity in the graph; scaling cannot fix it |
| NaN in float16, clean in bfloat16 | Range problem: overflow in attention or in a sum |
| NaN in both, clean in float32 | Precision: subtraction of close values, or epsilon too small |
| NaN in all three | Not a precision matter; debug the training itself |

## Pitfalls

- **Epsilon below the format's range becomes zero.** `1e-8` is 0 in float16, so `x / (norm + 1e-8)` divides by zero. Use `1e-4` or a float32 region.
- **Clipping before `unscale_`** compares scaled gradients with an unscaled threshold, which shrinks nearly every update to nothing.
- **`unscale_` may run once per optimiser per step.** With accumulation, call it only after the final micro-batch.
- **Skipped steps still advance the scheduler.** `scaler.step` omits the update on infinities. Compare `scaler.get_scale()` before and after `update()` if exact step counts matter.
- **`BCELoss` raises in CUDA autocast regions.** Use `binary_cross_entropy_with_logits`.
- **`torch.cuda.amp.GradScaler` and `torch.cuda.amp.autocast` are deprecated** in favour of `torch.amp`.
- **Save the scaler's state** in checkpoints, or each resume repeats the calibration skips.

## Verify

- Final validation metric in AMP and float32 agree within the spread of three seeds.
- Log the scale and the count of skipped steps: under roughly 1% after warm-up.
- Report samples/s and `torch.cuda.max_memory_allocated()` for both. No gain usually means that tensor cores were not the limit.

## References

- [PyTorch: automatic mixed precision examples](https://docs.pytorch.org/docs/stable/notes/amp_examples.html)
- [PyTorch: torch.amp](https://docs.pytorch.org/docs/stable/amp.html)
- [Micikevicius et al.: Mixed precision training](https://arxiv.org/abs/1710.03740)
