---
name: quantize-neural-networks
description: Quantise models to int8 or int4 with the scheme that suits the hardware, representative calibration, per-layer error analysis and QAT as a last step. Use when cutting model size or CPU latency, when int8 accuracy collapses, when the quantised model is slower than float, or when migrating from torch.ao.quantization. Not for lower-precision training; see train-with-mixed-precision.
license: MIT
metadata:
  subcategory: production
  technologies: pytorch, torchao, onnxruntime
  stage: optimize
  level: senior
  environment: any
  tools: python, torchao, onnxruntime
  outputs: quantised model, accuracy and latency comparison, list of excluded layers
  related: export-models-to-onnx, train-with-mixed-precision, distill-models, prune-neural-networks, serve-open-models-with-vllm
  version: '1.0'
  provenance: original
---

# Quantise neural networks

End state: a model that is faster on the target device, within an agreed loss of the task metric, with the layers left in float listed and explained.

## Workflow

1. **Benchmark float32 and float16 or bfloat16 on the target device.** On GPUs, half precision is often enough and costs nothing in accuracy.
2. **Pick the scheme** from the table. Availability of fast kernels on that chip decides more than theory does.
3. **Prepare the graph before quantising**: fuse convolution with batch norm, infer shapes. In ONNX Runtime:

   ```bash
   python -m onnxruntime.quantization.preprocess --input model.onnx --output model.prep.onnx
   ```

4. **Calibrate (static only)** with 100-500 *production-like* inputs passed through the production preprocessing. Random noise, or one class only, gives wrong ranges.
5. **Quantise, then score the task metric**, by slice as well. Weight error or cosine similarity is only a diagnostic.
6. **If accuracy falls, locate it.** Quantise one block at a time, or compare activations through `onnxruntime.quantization.qdq_loss_debug`. Usually a few layers cause most of the damage; exclude them with `nodes_to_exclude`.
7. **Only then consider quantisation-aware training**, fine-tuning for a small share of the original schedule.

## Decisions

| Model and target | Begin with |
|---|---|
| Transformer or RNN on CPU | Dynamic int8 |
| CNN on CPU | Static int8, QDQ format, per-channel weights |
| Large transformer on GPU, limited by memory bandwidth | Weight-only int4, groups of 32-128 |
| GPU with FP8 support, limited by compute | float8 dynamic |
| Accuracy budget missed after exclusions | QAT |

In torchao, `quantize_` changes the model in place and only touches `nn.Linear` by default. Select layers by name:

```python
import torch
from torchao.quantization import Int8DynamicActivationInt8WeightConfig, quantize_

def body_only(module, name):
    return isinstance(module, torch.nn.Linear) and not name.startswith("head")

quantize_(model, Int8DynamicActivationInt8WeightConfig(), filter_fn=body_only)
```

## Pitfalls

- **`torch.ao.quantization` is deprecated.** Its documentation directs eager-mode users to torchao's `quantize_`, and FX users to torchao's `pt2e` flow.
- **MinMax calibration lets a single outlier stretch the range**, wasting most of the 256 levels. Try `Percentile` or `Entropy`.
- **Accuracy drop on older x86 only.** On AVX2 and AVX-512 without VNNI, the U8S8 instruction can saturate at 16 bits. Use `reduce_range=True` or U8U8 there. Testing on a newer CPU or on Arm hides it.
- **S8S8 with the QOperator format is slow on x86-64**; keep QDQ. ONNX Runtime on GPU supports S8S8 only.
- **Slower than float** means unfused quantise and dequantise pairs, or kernels missing for that type. Inspect the optimised graph.
- **First, last and normalisation layers** are sensitive and cheap. Leave them in float from the outset.
- **`QATConfig` does not accept every base config.** In torchao 0.18, the int8-dynamic-int8-weight config raises "Unexpected base config" at the prepare step. Try the convert path on a toy model before spending GPU time.

## Verify

- Task metric, p50 and p99 latency, peak memory and file size are listed for float and quantised versions on the same device and thread count.
- The rate of changed decisions against the float model is reported; equal averages can hide many flips.
- Repeat calibration with a different sample: accuracy moves by less than the budget.

## References

- [ONNX Runtime: quantize ONNX models](https://onnxruntime.ai/docs/performance/model-optimizations/quantization.html)
- [torchao: inference workflows](https://docs.pytorch.org/ao/stable/workflows/inference.html)
- [torchao: quantization-aware training](https://docs.pytorch.org/ao/stable/workflows/qat.html)
