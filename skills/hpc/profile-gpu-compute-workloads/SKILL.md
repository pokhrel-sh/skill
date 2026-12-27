---
name: profile-gpu-compute-workloads
description: Find what limits a CUDA compute program, from idle gaps on the timeline down to occupancy, stalls and memory in one kernel, using Nsight Systems then Nsight Compute. Use when nvidia-smi shows 100% but throughput is poor, when a kernel rewrite brought no gain, or before tuning any GPU code. Not for graphics frames; see profile-gpu-frames.
license: MIT
metadata:
  subcategory: accelerators
  technologies: cuda, nsight, nvidia
  stage: optimize
  level: senior
  environment: linux
  tools: nsys, ncu, nvidia-smi
  outputs: timeline report, kernel ranking, bottleneck statement, before and after numbers
  related: manage-cuda-host-device-transfers, debug-cuda-correctness, apply-roofline-model, fix-gpu-underutilization-in-training, profile-gpu-frames
  version: '1.0'
  provenance: original
---

# Profile GPU compute workloads

End state: one sentence naming the limit, with the number that proves it, and the same number measured after the change.

## Why not nvidia-smi

Its utilisation is the fraction of time in which *at least one* kernel was running. A single thread on a single core of the GPU reads as 100%. Use it only to notice that a GPU is idle.

## Workflow

1. **Annotate phases with NVTX ranges** (`nvtxRangePushA`, `nvtxRangePop`), so tool output speaks in terms of your steps.
2. **Take the timeline first.** Skip start-up and limit the capture to a few steady-state steps:

   ```bash
   nsys profile --trace=cuda,nvtx --gpu-metrics-devices=0 -o run ./app
   nsys stats --report cuda_gpu_kern_sum,cuda_api_sum run.nsys-rep
   nsys analyze --rule gpu_gaps,gpu_time_util,cuda_api_sync run.nsys-rep
   ```

3. **Decide which level has the problem:**

   | Timeline shows | Go to |
   |---|---|
   | Gaps between kernels, host busy | CPU code: data loading, launch rate, synchronisation calls |
   | Copies alone on the timeline | Transfers |
   | Thousands of kernels of a few microseconds | Fuse or batch them; launch overhead dominates |
   | Dense kernels, one with most of the time | Step 4 |

4. **Profile that kernel only:**

   ```bash
   ncu --set full --kernel-name "$KERNEL" --launch-count 3 -o kernel ./app
   ```

   The default is a small basic set without the memory and stall sections, which explains many empty-looking reports.
5. **Read sections in this order**: utilisation of compute and memory, memory workload, scheduler statistics, stall reasons by source line. Compile with `-lineinfo` for the last.
6. **Change one thing, then repeat the same command on the same input.**

## Reading a kernel

- *Memory near its bandwidth limit*: reduce bytes, improve locality, compress types. More compute tuning is wasted.
- *Low cache hit rate and many bytes per instruction*: the access pattern is not coalesced; switch from array-of-structs to struct-of-arrays.
- *Few warps eligible per cycle, long-latency stalls*: raise occupancy by using fewer registers or less shared memory per block.
- *Good occupancy, low instruction utilisation*: divergence, or barriers with uneven work.

Higher occupancy is not a goal in itself. It helps hide latency, and stops helping once the kernel is limited by bandwidth or compute.

## Pitfalls

- **Counter collection replays the kernel**, saving and restoring memory between passes, so wall time under `ncu` is meaningless. Take times from `nsys` or from an unprofiled run.
- **Kernels that wait for the host or another process hang under kernel replay.** Use `--replay-mode application`, which needs deterministic launches.
- **Timing asynchronous launches with a CPU timer** measures the launch. Synchronise the stream, or use events.
- **The first launch includes lazy module loading and possibly PTX compilation.** Warm up before measuring.
- **Clocks drift with temperature and power.** Record them with the result, and compare runs made at the same clocks.

On AMD hardware the same two-step method applies with ROCm Systems Profiler for the timeline and ROCm Compute Profiler for counters.

## Verify

- End-to-end time per step improved by about the amount predicted from the kernel's share of the timeline.
- The limiting metric itself moved. If only the time changed, look for clock or input differences.
- Save both reports with the commit, the driver version and the GPU model.

## References

- [Nsight Systems user guide](https://docs.nvidia.com/nsight-systems/UserGuide/index.html)
- [Nsight Compute profiling guide](https://docs.nvidia.com/nsight-compute/ProfilingGuide/index.html)
- [Nsight Compute CLI](https://docs.nvidia.com/nsight-compute/NsightComputeCli/index.html)
