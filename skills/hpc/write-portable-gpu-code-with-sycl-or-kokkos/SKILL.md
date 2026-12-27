---
name: write-portable-gpu-code-with-sycl-or-kokkos
description: Choose between SYCL and Kokkos and write single-source kernels that run correctly and fast on NVIDIA, AMD, Intel and CPUs. Use when a CUDA code must run on other vendors, when a port is correct but several times slower on one backend, or when a lambda crashes only on the GPU build. Not for C99 kernels compiled at run time; see write-opencl-programs.
license: MIT
metadata:
  subcategory: accelerators
  technologies: sycl, kokkos, c++
  stage: implement
  level: senior
  environment: linux
  tools: cmake, dpc++, adaptivecpp
  outputs: portable kernels, backend build matrix, per-backend performance table
  related: write-opencl-programs, profile-gpu-compute-workloads, debug-cuda-correctness, manage-cuda-host-device-transfers, parallelize-loops-with-openmp
  version: '1.0'
  provenance: original
---

# Write portable GPU code with SYCL or Kokkos

End state: one source, tested on every target backend, with performance on each compared against a native or previous version.

## Decisions

| Situation | Lean towards |
|---|---|
| Multidimensional arrays, stencils, CFD; layout must differ between CPU and GPU | Kokkos, whose Views switch layout per backend |
| You want a Khronos standard with several compilers, or Intel GPUs first | SYCL 2020 |
| Existing CUDA code, tasks with explicit dependencies | SYCL with USM and events is the closest translation |
| Mostly standard algorithms | Kokkos algorithms, oneDPL, or the vendor's `std::par` |

Check toolchains first. Kokkos 5 requires C++20, which excludes older host compilers and CMake versions.

## Workflow

1. **Port one representative kernel and its data path** before committing. Include the hardest part, such as a scatter-add or a hierarchical loop.
2. **Keep device data in the framework's containers**, with explicit copies at phase boundaries: `Kokkos::deep_copy` with mirror views, or USM device memory with `queue::memcpy`.
3. **Express parallelism at the widest level the algorithm allows** and leave team or work-group sizes automatic at first. Constants tuned for one GPU are the main portability leak.
4. **Resolve scatter conflicts explicitly**, with atomics for GPUs and duplication for CPUs. `Kokkos::ScatterView` chooses for you.
5. **Build three configurations from the first day**: serial with bounds checks (`-DKokkos_ENABLE_DEBUG_BOUNDS_CHECK=ON`), multithreaded CPU, and GPU.
6. **Tune per backend last**, behind named policies instead of `#ifdef`s in kernels.

## Rules that bite

*Kokkos*
- The default layout is `LayoutLeft` on GPUs and `LayoutRight` on CPUs. Iterate with the leftmost index as the parallel one, and never hand `data()` to BLAS without fixing the layout.
- `parallel_for` may return before the work is done. A `parallel_reduce` into a scalar blocks, but into a View it may not; call `fence()` before reading the result.
- Allocation initialises by default. Skip that with `view_alloc("x", WithoutInitializing)` only for data you overwrite completely.
- A lambda in a member function that uses members captures `this`. Use `KOKKOS_CLASS_LAMBDA`, or copy members to locals.

*SYCL*
- The default queue is out of order. USM operations have no automatic dependencies, so pass events or create the queue with `property::queue::in_order()`.
- Buffer destructors block only when the buffer was constructed with host memory that needs a copy back.
- Device errors go to an `async_handler`. The default one reports and then terminates, at `wait_and_throw()` or at some later point.
- Not every GPU supports double precision. Query `aspect::fp64` and fail early with a clear message.
- In an `nd_range`, the global size must be divisible by the local size, or submission throws `errc::nd_range`.

## Pitfalls

- **Correct but slow on one side** is usually layout or loop order. Check this before blaming the framework.
- **Host-only features in kernels**: exceptions, virtual calls on objects built on the host, `std::vector`, and static state all compile in some places and fail elsewhere.
- **Reductions differ in the last digits between backends.** Set a tolerance before the first cross-backend comparison.

## Verify

- The same test suite passes on every configuration, with bounds checking on for the serial build.
- Table per kernel: native time, portable time, ratio, for each device. Investigate anything beyond about 1.3x, starting with occupancy and memory layout.
- Run on real hardware of each vendor before a release. An emulated or CPU backend does not expose missing fences.

## References

- [SYCL 2020 specification](https://registry.khronos.org/SYCL/specs/sycl-2020/html/sycl-2020.html)
- [Kokkos programming guide: Views and layouts](https://kokkos.org/kokkos-core-wiki/ProgrammingGuide/View.html)
- [Kokkos parallel_reduce semantics](https://kokkos.org/kokkos-core-wiki/API/core/parallel-dispatch/parallel_reduce.html)
