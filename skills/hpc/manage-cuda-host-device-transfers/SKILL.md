---
name: manage-cuda-host-device-transfers
description: Reduce and hide PCIe or NVLink copy cost with pinned memory, streams, prefetching and correct lifetime rules. Use when a profile shows memcpy time rivaling kernel time, when cudaMemcpyAsync blocks anyway, when unified memory thrashes with page faults, or when data is corrupted after switching to async copies. Not for finding the bottleneck first; see profile-gpu-compute-workloads.
license: MIT
metadata:
  subcategory: accelerators
  technologies: cuda, c++, nvidia
  stage: optimize
  level: senior
  environment: linux
  tools: nsys, nvbandwidth, nvidia-smi
  outputs: transfer strategy, overlapped pipeline, before and after timeline
  related: profile-gpu-compute-workloads, debug-cuda-correctness, optimize-for-numa, fix-gpu-underutilization-in-training, write-portable-gpu-code-with-sycl-or-kokkos
  version: '1.0'
  provenance: original
---

# Manage CUDA host-device transfers

End state: the timeline shows copies overlapping kernels, bytes moved per step are justified, and achieved bandwidth is close to what the link delivers.

## Baseline

```bash
nvbandwidth -l
nsys profile --trace=cuda,nvtx -o before ./app
nsys stats --report cuda_gpu_mem_time_sum,cuda_gpu_mem_size_sum before.nsys-rep
nsys analyze --rule cuda_memcpy_async,cuda_memcpy_sync,cuda_api_sync before.nsys-rep
```

Record bytes per step, copy time, GPU idle time and achieved GB/s. Compare the last with the host-to-device cases of nvbandwidth on the same machine. The `cuda_memcpy_async` rule lists asynchronous calls that used pageable memory, which is usually the whole answer.

## Workflow

1. **Remove copies first.** Keep intermediates on the device, compute the small reduction there instead of downloading the array, and send indexes instead of rebuilt structures.
2. **Pin the staging buffers** (`cudaMallocHost`), allocated once and reused. Pinning is slow and takes memory from the rest of the system, so never pin per iteration.
3. **Overlap with three streams**: upload N+1, compute N, download N-1. Order them by `cudaEventRecord` and `cudaStreamWaitEvent`, not by host-side synchronisation. Double-buffer both ends.
4. **Batch small transfers.** Hundreds of copies of a few kilobytes cost mostly launch overhead; pack them into one buffer.
5. **Allocate staging on the CPU node nearest the GPU.** `nvidia-smi topo -m` shows the affinity.

## What the call really does

| Copy | Behaviour |
|---|---|
| `cudaMemcpyAsync`, pinned host memory | Asynchronous. The host must not touch the buffer until the copy completes |
| `cudaMemcpyAsync`, pageable host memory | May synchronise with the stream and stage the data first |
| `cudaMemcpy`, pageable host to device | Returns once the data is staged, possibly before it reaches the device |
| `cudaMemcpy`, device to host | Returns after completion |

## Unified memory

- Without hints, each first touch is a page fault. Call `cudaMemPrefetchAsync` before the kernel, and `cudaMemAdvise` with read-mostly for shared inputs.
- **The prefetch signature changed.** CUDA 13 takes a `cudaMemLocation` and flags. The 12.x version takes an integer device, and offers the new form as `cudaMemPrefetchAsync_v2`. Code meant for both needs a version check.
- On Windows and WSL, where `concurrentManagedAccess` is 0, the CPU must not touch managed memory while a kernel is active, and allocations cannot exceed GPU memory.

## Pitfalls

- **Corruption after going asynchronous** almost always means the producer refilled the staging buffer early. Reuse it only after its event has completed.
- **Reading write-combined memory** (`cudaHostAllocWriteCombined`) from the CPU is extremely slow. Use it only for write-once uploads.
- **A link running below its rated width.** Check `nvidia-smi --query-gpu=pcie.link.gen.current,pcie.link.width.current --format=csv` *under load*, because idle GPUs drop the link generation to save power.
- **`cudaMalloc` or `cudaFree` in the loop** can synchronise and destroy the overlap. Use a pool or `cudaMallocAsync`.

## Verify

- The new timeline shows copy and kernel rows active together, and the `gpu_gaps` rule reports fewer idle spans.
- Total step time fell. Faster copies with an unchanged step mean that something else was the limit.
- Output is bit-identical to the synchronous version on a fixed input.
- Run for an hour with pinned memory at its final size, and confirm that the host does not start swapping.

## References

- [CUDA API synchronisation behaviour](https://docs.nvidia.com/cuda/cuda-runtime-api/api-sync-behavior.html)
- [CUDA programming guide: unified memory](https://docs.nvidia.com/cuda/cuda-programming-guide/04-special-topics/unified-memory.html)
- [nvbandwidth](https://github.com/NVIDIA/nvbandwidth)
- [Nsight Systems user guide](https://docs.nvidia.com/nsight-systems/UserGuide/index.html)
