---
name: export-models-to-onnx
description: Export PyTorch models to ONNX with the torch.export-based exporter, dynamic shapes, preprocessing decisions, numerical parity checks and provider verification. Use when an exported model only accepts one batch size, when outputs differ from PyTorch, when the .onnx.data file is missing at load, or when CUDA inference silently runs on CPU. Not for shrinking weights; see quantize-neural-networks.
license: MIT
metadata:
  subcategory: production
  technologies: pytorch, onnx, onnxruntime
  stage: release
  level: mid
  environment: any
  tools: python, onnxruntime
  outputs: ONNX artefact with metadata, parity test, supported shape range
  related: quantize-neural-networks, serve-models-at-low-latency, deploy-vision-models-to-edge, structure-pytorch-training-code
  version: '1.0'
  provenance: original
---

# Export models to ONNX

End state: an artefact that reproduces the source model within a stated tolerance across the promised shape range, on the runtime and provider used in production.

## Workflow

1. **List the runtime's limits first**: its version, maximum opset, and execution provider. These choose `opset_version`; do not take the newest by default.
2. **Set `model.eval()`.** The exporter records the mode it finds. In training mode a `Dropout` node ends up in the graph.
3. **Declare what varies.** Everything not declared is fixed at the example's size. Give the example a batch of 2 or more, so that a stray `squeeze()` or broadcast does not disappear unnoticed:

   ```python
   import torch

   batch = torch.export.Dim("batch", min=1, max=64)
   program = torch.onnx.export(
       model.eval(), (example,),
       input_names=["x"], output_names=["y"],
       dynamic_shapes=({0: batch},),
       opset_version=20, verify=True, report=True,
   )
   program.save("model.onnx")
   ```

4. **Decide where preprocessing lives.** Putting normalisation inside the graph removes one source of skew between training and serving. Tokenising and image decoding usually stay outside.
5. **Compare on real inputs**, at several batch sizes and lengths, against the original in float32. Look at the maximum absolute difference and at how often the decision changes.
6. **Attach metadata**: model version, input layout and range, class order, source commit.

## Reading differences

| Difference | Suspect |
|---|---|
| About 1e-6 to 1e-4 | Normal floating-point variation between kernels |
| Constant offset or scale | Preprocessing, channel order, normalisation applied twice |
| Only at other batch sizes or lengths | A shape frozen as a constant during tracing |
| Random between calls | Exported in training mode |
| Only in resized images | Interpolation or `align_corners` handling |
| Only after graph optimisation | Set `ORT_DISABLE_ALL` and re-enable by level to find the pass |

## Pitfalls

- **The `dynamo=True` exporter is the default since PyTorch 2.9**, and it takes `dynamic_shapes`. `dynamic_axes` belongs to the old TorchScript route and is deprecated here. Tutorials that mix them are out of date.
- **Weights may be in a second file.** Exporting straight to a path writes `model.onnx.data` alongside, because `external_data=True` is the default. Copying only the `.onnx` file fails at load time. For models under 2 GB, `program.save(path)` keeps one file.
- **Python control flow is resolved at export.** An `if` that depends on tensor values either fails or is fixed to one branch; rewrite it with `torch.cond` or `torch.where`.
- **Non-tensor arguments become constants** in the graph, without a warning at inference.
- **Missing CUDA support does not raise.** ONNX Runtime warns and falls back to CPU. Check `session.get_providers()` at start-up and refuse to start if the expected one is absent.
- **The CPU and GPU wheels conflict.** Install either `onnxruntime` or `onnxruntime-gpu` in an environment, never both.

## Verify

- `onnx.checker.check_model(path)` passes, and the model loads in the *production* image, not only on your laptop.
- Parity holds at the smallest, a middle and the largest declared size.
- The task metric on the full evaluation set matches PyTorch to the last reported digit.
- Benchmark against `torch.compile`: if ONNX is not faster, drop the extra artefact.

## References

- [PyTorch: torch.onnx](https://docs.pytorch.org/docs/stable/onnx.html)
- [PyTorch: torch.export-based exporter](https://docs.pytorch.org/docs/stable/onnx_export.html)
- [ONNX Runtime: CUDA execution provider](https://onnxruntime.ai/docs/execution-providers/CUDA-ExecutionProvider.html)
