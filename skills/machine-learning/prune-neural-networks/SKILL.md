---
name: prune-neural-networks
description: Remove weights, channels or heads so that a network gets measurably faster or smaller, with dependency-aware surgery, gradual schedules and fair controls. Use when a pruned model has 90% zeros but the same size and speed, when accuracy collapses after pruning, or when choosing between pruning, quantisation and a smaller model. Not for training a small model from a big one; see distill-models.
license: MIT
metadata:
  subcategory: production
  technologies: pytorch
  stage: optimize
  level: senior
  environment: any
  tools: python, pytorch
  outputs: sensitivity curve, physically smaller model, comparison with a small dense model
  related: distill-models, quantize-neural-networks, serve-models-at-low-latency, deploy-vision-models-to-edge, export-models-to-onnx
  version: '1.0'
  provenance: original
---

# Prune neural networks

End state: a network with fewer operations actually executed on the target device, compared fairly against a dense network of the same final cost.

## Workflow

1. **Ask what the runtime can exploit.** Scattered zeros speed nothing up in ordinary dense kernels. If no sparse kernel or compressed format exists on the target, prune whole channels, heads or layers.
2. **Try the cheap alternatives first**: half precision, int8, a smaller architecture. Pruning is the most laborious option.
3. **Measure sensitivity.** Prune each layer alone at 25, 50 and 75%, and plot the metric. Some layers tolerate 75%, others break at 10%; a uniform ratio wastes both.
4. **Prune gradually while training.** Raise sparsity over many steps with recovery in between. One large cut is worse than the same amount in stages.
5. **Remove structures physically.** Taking out channel k from a convolution also means slicing its batch norm, the next layer's input, and everything tied through a residual addition.
6. **Fine-tune** at a rate between the final and the peak training rate, then export and measure.

## Decisions

| Goal | Approach |
|---|---|
| Lower latency on GPU or phone | Structured: channels, heads, whole blocks |
| Smaller download only | Unstructured, plus compression of the file |
| CPU engine with sparse kernels | Unstructured or block sparsity, generally 80% and above |
| Transformer too slow | Drop entire layers first; then heads and feed-forward width |
| Accuracy budget near zero | Quantise instead |

## What `torch.nn.utils.prune` does

It multiplies by a mask, and nothing gets smaller. In detail:

- While pruning is active, the state dict holds `weight_orig` *and* `weight_mask`, so the checkpoint is about **twice** the size.
- `prune.remove(module, "weight")` bakes in the zeros. The tensor keeps its shape, and the file returns to its original size.
- Repeated calls compound on what is left: 50% twice yields 75%, not 100% and not 50%.
- `ln_structured` zeroes entire channels but leaves them in place, so latency stays unchanged until you rebuild the layers.

```python
import torch.nn.utils.prune as prune

targets = [(m, "weight") for m in model.modules() if isinstance(m, torch.nn.Conv2d)]
prune.global_unstructured(targets, pruning_method=prune.L1Unstructured, amount=0.5)
sparsity = sum(int((m.weight == 0).sum()) for m, _ in targets) / sum(m.weight.numel() for m, _ in targets)
```

## Pitfalls

- **Training after `prune.remove` brings weights back.** The mask is gone, so one optimiser step makes zeros non-zero. Fine-tune first, remove last.
- **Global magnitude ranking empties small layers.** Cap the ratio per layer, or a bottleneck may be cut off.
- **Multiply-accumulate counts mislead.** Memory access, and channel counts not divisible by 8 or 16, can make a "40% lighter" layer no faster. Round to hardware-friendly widths.
- **Stale batch-norm statistics** after surgery look like lost accuracy. Recompute them with a few hundred training batches before judging.
- **The control is missing.** A dense network of the pruned shape, trained from scratch for as long, sometimes equals the pruned one. Then the architecture was the finding.

## Verify

- Latency and peak memory on the target, before and after, at the same batch size and thread count.
- The exported file's tensor shapes are actually smaller.
- The accuracy-latency plot includes the original, the pruned, the small dense and the int8 variants.

## References

- [PyTorch: pruning tutorial](https://docs.pytorch.org/tutorials/intermediate/pruning_tutorial.html)
- [Liu et al.: Rethinking the value of network pruning](https://arxiv.org/abs/1810.05270)
- [Blalock et al.: What is the state of neural network pruning?](https://arxiv.org/abs/2003.03033)
