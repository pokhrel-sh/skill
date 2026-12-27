---
name: profile-gpu-frames
description: Measure where GPU time goes with timestamps and vendor profilers, separate CPU limits from GPU limits, and avoid misleading clocks. Use when frame rate is low and nobody knows why, pass timings do not add up to the frame, numbers change between runs, or an optimisation shows no gain. For CUDA or OpenCL kernels see profile-gpu-compute-workloads.
license: MIT
metadata:
  subcategory: diagnosis
  technologies: vulkan, direct3d 12, metal
  stage: optimize
  level: mid
  environment: any
  tools: pix, nsight graphics, radeon gpu profiler, xcode instruments
  outputs: bottleneck statement, per-pass timing table, before and after captures
  related: reduce-draw-calls-and-overdraw, set-game-frame-and-memory-budgets, eliminate-game-frame-hitches, optimize-for-tile-based-mobile-gpus, profile-unity-cpu-and-gpu
  version: '1.0'
  provenance: original
---

# Profile GPU frames

End state: a sentence such as "limited by pixel shading in the lighting pass, 5.1 of 14 ms at 1440p", backed by repeatable measurements.

## Workflow

1. **Work in milliseconds**, on a release build, without validation layers, with vertical sync and frame caps off.
2. **Decide CPU or GPU.** Drop the render resolution to a quarter. If frame time is unchanged, the GPU's pixel work is not the limit. Confirm by checking where the CPU waits: time blocked in present or on a fence means the GPU is behind.
3. **Stabilise clocks.** GPUs reduce frequency under light load, so a capped 60 Hz game reports inflated pass times. For comparisons lock clocks:
   - NVIDIA, as administrator: `nvidia-smi -lgc 1500`, then `nvidia-smi -rgc` to restore.
   - D3D12: `SetStablePowerState(TRUE)` in Developer Mode, for test builds only.
4. **Instrument passes** with timestamp queries, resolved into a buffer read two or three frames later. Multiply by `timestampPeriod` in Vulkan, or divide by `GetTimestampFrequency` in D3D12. Reading in the same frame forces a stall that changes the result.
5. **Take a vendor trace** for the slowest pass, on that vendor's hardware. Look at what is saturated: vertex work, rasterisation, shader units, texture or memory bandwidth, or gaps with nothing running.
6. **Confirm with experiments**:

   | Change | A large drop means |
   |---|---|
   | 1x1 scissor | Pixel work |
   | 1x1 textures or a high mip bias | Texture bandwidth |
   | Trivial pixel shader | Shader arithmetic |
   | Lower LOD everywhere | Vertex or triangle throughput |

7. **Change one thing and repeat** at the same camera with the same clocks. Report the median and 95th percentile over several hundred frames.

## Pitfalls

- Passes overlap on the GPU, so their times may total more than the frame. Optimising one can yield less than its reported time.
- A timestamp written at the top of the pipe records when the command was reached, not when earlier work ended. Use bottom-of-pipe or all-commands stages for both ends.
- On tile-based GPUs, timestamps inside a render pass have little meaning because work is reordered by tile. Time whole passes.
- The first seconds after a level load include pipeline creation and streaming. Discard them.
- Removing a barrier's stall often just moves the wait to the next pass. Judge by whole-frame time.
- Laptops switch power modes on battery, and phones throttle after a few minutes.

## Verify

- Two runs without changes differ by less than about 2%. If not, the setup is not ready for comparisons.
- The sum of passes plus idle gaps accounts for the frame on the trace timeline.
- Compare images before and after an optimisation, since the fastest pass is one that quietly stopped drawing.
- Repeat on the lowest supported GPU. The bottleneck often differs from the developer's machine.

## References

- [PIX on Windows documentation](https://devblogs.microsoft.com/pix/documentation/)
- [Radeon GPU Profiler](https://gpuopen.com/rgp/)
- [The peak-performance-percentage analysis method](https://developer.nvidia.com/blog/the-peak-performance-analysis-method-for-optimizing-any-gpu-workload/)
- [SetStablePowerState](https://learn.microsoft.com/en-us/windows/win32/api/d3d12/nf-d3d12-id3d12device-setstablepowerstate)
