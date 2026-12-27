---
name: write-compute-shader-algorithms
description: Write portable compute shaders for reductions, prefix sums, sorting, compaction and image filters with correct barriers, group sizes and tests. Use when results are nondeterministic, differ across GPU vendors, a dispatch hangs the device, indirect arguments are stale, or choosing between subgroup operations and shared memory. For CUDA-specific faults see debug-cuda-correctness.
license: MIT
metadata:
  subcategory: compute
  technologies: hlsl, glsl, wgsl, metal
  stage: implement
  level: senior
  environment: any
  tools: renderdoc, gpu profiler
  outputs: compute kernels, cpu reference, cross-vendor tests
  related: implement-gpu-driven-rendering, debug-cuda-correctness, profile-gpu-compute-workloads, build-webgpu-renderer, write-debuggable-shaders
  version: '1.0'
  provenance: original
---

# Write compute shader algorithms

End state: the kernel gives the same result as a CPU reference on every target vendor, for awkward sizes, within the time a single submission is allowed.

## Workflow

1. **Write the CPU version first** and keep it in the test suite. For integer work require exact equality. For floats define a tolerance, because parallel reduction changes the order of addition.
2. **Pick the group size** from the data and limits. 64 invocations (8x8 for images) is a safe start. Guaranteed maxima differ:

   | API | Invocations per group | Shared memory |
   |---|---|---|
   | D3D12 | 1,024 | 32 KB |
   | Vulkan 1.0 to 1.3 | 128 | 16 KB |
   | WebGPU defaults | 256 | 16 KB |

3. **Dispatch by rounding up**: `(n + groupSize - 1) / groupSize`, with a bounds test inside. A single dimension is limited to 65,535 groups, so fold large 1D work into two dimensions.
4. **Synchronise at the right scope.** `GroupMemoryBarrierWithGroupSync` covers shared memory **within one group**. Nothing in the shader makes another group's writes visible reliably; split the work into passes with an API barrier between them.
5. **Select a scan with portable guarantees.** Reduce-then-scan works everywhere. Single-pass scans that spin on a neighbour's result depend on forward progress between groups, which no graphics API promises and which fails on some Apple and mobile GPUs.
6. **Use subgroup operations** for speed after querying support. Width is 4 to 128 depending on GPU, and may vary between pipelines on Intel. Never hard-code 32; read it at runtime or request a fixed size.
7. **Produce indirect arguments in a separate small dispatch**, then transition the buffer to its indirect-argument state.
8. **Split long work.** Windows resets the GPU after about two seconds by default, and browsers have watchdogs of their own.

## Pitfalls

- Shared variables are not zeroed in HLSL or GLSL by default. WGSL does zero them. Code moved from WebGPU loses this silently.
- `coherent` or `globallycoherent` affects visibility, not ordering. It does not replace a barrier.
- `vec3` arrays in storage buffers occupy 16 bytes per element under std430. Declare floats or use scalar layout.
- Reading and writing the same image in a blur makes results depend on scheduling. Alternate between two.
- Floating-point atomics are optional features on most APIs. Use fixed point in 32-bit integers, checking for overflow.
- An early `return` before a group barrier in some invocations is undefined behaviour, often a hang.

## Verify

- Test sizes 0, 1, groupSize - 1, groupSize, groupSize + 1, a prime, and the maximum, with random and adversarial data.
- Run each case 100 times and hash the output. Any variation is a race.
- Run on at least two vendors plus a software implementation such as Lavapipe or WARP, which has unusual subgroup widths.
- Bind output buffers with guard regions filled with a pattern, and check that they survive.
- For image kernels, look at the output and its difference from the reference, particularly at tile borders and image edges.

## References

- [Vulkan subgroup tutorial](https://www.khronos.org/blog/vulkan-subgroup-tutorial)
- [WGSL: memory model and barriers](https://www.w3.org/TR/WGSL/#sync-builtin-functions)
- [Prefix sums on portable compute shaders (Raph Levien)](https://raphlinus.github.io/gpu/2021/11/17/prefix-sum-portable.html)
