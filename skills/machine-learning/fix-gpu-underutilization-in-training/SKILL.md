---
name: fix-gpu-underutilization-in-training
description: Find why training leaves the GPU idle or inefficient by separating input, host, synchronisation, kernel and communication time, then fixing the largest. Use when nvidia-smi shows low or sawtooth utilisation, when utilisation reads 100% but throughput is poor, when adding workers does not help, or when GPU spend is high per epoch. Not for custom CUDA kernels; see profile-gpu-compute-workloads.
license: MIT
metadata:
  subcategory: training
  technologies: pytorch, cuda
  stage: optimize
  level: senior
  environment: gpu
  tools: pytorch profiler, nvidia-smi, dcgm
  outputs: step-time breakdown, before and after throughput, loader settings
  related: profile-gpu-compute-workloads, train-with-mixed-precision, scale-training-with-ddp-and-fsdp, manage-cuda-host-device-transfers, profile-python-cpu-and-memory
  version: '1.0'
  provenance: original
---

# Fix GPU under-utilisation in training

End state: samples per second raised against a recorded baseline, with the step-time breakdown showing which wait was removed and what limits the job now.

## Workflow

1. **Record the baseline in samples/s** over steps 50-250, after compilation and cache warm-up. Percent utilisation is a hint, not the objective.
2. **Run the synthetic-data test.** Feed one cached batch, already on the GPU, for 200 steps.
   - Much faster: the input pipeline is the limit. Go to step 3.
   - Same speed: the model, host code or synchronisation is the limit. Go to step 4.
3. **Time the loader alone**, iterating with no model. If it cannot deliver 1.5 times the synthetic rate, fix storage reads, decoding and augmentation in that order.
4. **Profile a few steps** and look for gaps between kernels on the GPU row:

   ```python
   from torch.profiler import ProfilerActivity, profile, schedule, tensorboard_trace_handler

   with profile(
       activities=[ProfilerActivity.CPU, ProfilerActivity.CUDA],
       schedule=schedule(wait=10, warmup=5, active=3, repeat=1),
       on_trace_ready=tensorboard_trace_handler("trace"),
   ) as prof:
       for batch in loader:
           train_step(batch)
           prof.step()
   ```

5. **Change one thing, re-measure samples/s**, and keep the change only if it helps.

## Matching evidence to a fix

| Evidence | Fix |
|---|---|
| Gap before each step, workers at full CPU | More `num_workers`, cheaper decoding, pre-resized shards, or decode on GPU |
| Gap before each step, workers idle in I/O wait | Larger sequential shards, local NVMe cache, higher `prefetch_factor` |
| Long pause at each epoch start | `persistent_workers=True` |
| Slow copies | `pin_memory=True` *and* `.to(device, non_blocking=True)`; one without the other gains little |
| Many tiny kernels with gaps | `torch.compile`, larger batch, fused optimiser |
| Repeated `aten::item` or `nonzero` | Remove `.item()`, `print(tensor)`, boolean-mask indexing from the hot path |
| Kernels back to back, low tensor-core activity | Mixed precision, matrix sizes in multiples of 8, fused attention |

## Pitfalls

- **100% in `nvidia-smi` only means that at least one kernel was running** during the sample period. A job using a tiny share of the chip can show it. Use DCGM's `DCGM_FI_PROF_SM_ACTIVE` and `DCGM_FI_PROF_PIPE_TENSOR_ACTIVE` for real occupancy.
- **`num_workers=0` is the default**, so loading happens in the training process.
- **Containers miscount CPUs.** `os.cpu_count()` returns the host's cores, so 64 workers may fight over an 8-CPU quota. Check `nr_throttled` in `/sys/fs/cgroup/cpu.stat`.
- **Workers times library threads.** OpenCV or a BLAS inside each worker starts its own pool. Limit those to one thread.
- **Without `CUDA_LAUNCH_BLOCKING` or a trace, Python timers blame the wrong line**: the time appears at the first operation that waits, often `.item()`. Do not leave that variable set.
- **A larger batch raises throughput but may need more steps to converge.** Judge by time to target metric.
- **In multi-GPU jobs the slowest rank sets the pace.** Compare per-rank data time before touching the network.

## Verify

- Samples/s on real data reaches at least 90-95% of the synthetic-data rate.
- The new trace shows the targeted gap gone, and the loss curve against steps is unchanged.
- Throughput stays flat over an hour, which excludes page-cache and thermal effects.

## References

- [PyTorch: performance tuning guide](https://docs.pytorch.org/tutorials/recipes/recipes/tuning_guide.html)
- [PyTorch: profiler recipe](https://docs.pytorch.org/tutorials/recipes/recipes/profiler_recipe.html)
- [NVIDIA DCGM: profiling metrics](https://docs.nvidia.com/datacenter/dcgm/latest/user-guide/feature-overview.html)
