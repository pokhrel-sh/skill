---
name: serve-models-at-low-latency
description: Serve a model within a latency budget by separating queueing, feature, inference and copy time, then tuning threads, batching, warm-up and overload behaviour. Use when p99 inference latency is far above the median, when CPU pods throttle, when dynamic batching slows things down, or when first requests after a deploy time out. Not for LLM token serving; see serve-open-models-with-vllm.
license: MIT
metadata:
  subcategory: production
  technologies: onnxruntime, pytorch, triton
  stage: operate
  level: senior
  environment: cloud
  tools: python, load generator
  outputs: latency budget, serving configuration, load curve, overload policy
  related: serve-open-models-with-vllm, quantize-neural-networks, export-models-to-onnx, analyze-tail-latency, build-latency-budget-for-request
  version: '1.0'
  provenance: original
---

# Serve models at low latency

End state: a load curve showing p50 and p99 against arrival rate, a chosen operating point left of the knee, and defined behaviour beyond it.

## Workflow

1. **Time the stages per request**: queue wait, parsing, feature lookup, preprocessing, inference, postprocessing. In many services the model is not the largest part; remote feature fetches and image decoding often are.
2. **Generate load with an open model** (fixed arrival rate). A closed loop with N workers slows down along with the server and hides queueing.
3. **Fix threading before anything else.** Inference libraries size their pools from the machine, not the container quota. Set intra-op threads explicitly, then trade replicas against threads: `replicas x threads <= CPU limit`.

   ```python
   import onnxruntime as ort

   opts = ort.SessionOptions()
   opts.intra_op_num_threads = 2
   opts.inter_op_num_threads = 1
   opts.add_session_config_entry("session.intra_op.allow_spinning", "0")
   session = ort.InferenceSession(path, opts, providers=["CPUExecutionProvider"])
   ```

4. **Batch only if the hardware rewards it.** Measure latency at batch 1, 2, 4, 8 and 16. On a GPU the curve is flat at first, so batching is nearly free. On a CPU it is close to linear, so batching only adds waiting.
5. **Warm up before reporting ready**: run each batch size and input shape you will serve, then pass the readiness check.
6. **Bound the queue** and drop requests that have already missed their deadline. Serving expired work is what turns a spike into an outage.
7. **Define a fallback**: a cached score, a smaller model or a rule, recorded in the response.

## Decisions

| Finding | Act |
|---|---|
| p50 fine, p99 poor, CPU below limit | Throttling or oversubscription; cut threads, look at `nr_throttled` |
| Latency grows only with load | Queueing; add replicas or reduce the batch delay |
| Inference dominates at batch 1 | Quantise, distil or export to an optimised runtime |
| GPU below 30% busy | Dynamic batching, or several model instances per device |
| Long inputs hold up short ones | Bucket by length, or separate pools |

With Triton's dynamic batcher, start with `max_queue_delay_microseconds` at a small share (say 5-10%) of the latency budget.

## Pitfalls

- **Average CPU of 60% can coexist with throttling.** The quota is enforced in 100 ms periods; a burst of 16 threads spends a 4-CPU allowance in 25 ms, then sleeps.
- **ONNX Runtime threads spin while waiting.** That helps a dedicated machine and hurts shared pods.
- **CUDA timing without synchronisation** reports the launch, not the work.
- **An async web handler that runs inference directly** blocks the event loop, and health checks fail under load. Use a worker thread or process.
- **`torch.no_grad()` is not `model.eval()`.** The first saves memory, the second switches off dropout. Serving needs both; prefer `torch.inference_mode()`.
- **Autoscaling on CPU or GPU percent** reacts late. Use queue depth or in-flight requests, and count model load time in the reaction delay.

## Verify

- At 1.0 and 1.5 times peak traffic for 15 minutes: p99 is within budget at the first, and at the second excess requests fail quickly while accepted ones stay within it.
- A rolling deploy under load causes no latency spike.
- Predictions from the server equal the offline ones on 1,000 stored requests.

## References

- [ONNX Runtime: thread management](https://onnxruntime.ai/docs/performance/tune-performance/threading.html)
- [NVIDIA Triton: batchers](https://docs.nvidia.com/deeplearning/triton-inference-server/user-guide/docs/user_guide/batcher.html)
- [PyTorch: inference mode](https://docs.pytorch.org/docs/stable/generated/torch.autograd.grad_mode.inference_mode.html)
