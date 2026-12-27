---
name: write-opencl-programs
description: Write OpenCL host code and kernels that build, run and perform across vendors and drivers. Use when clBuildProgram fails without explanation, enqueue returns CL_INVALID_WORK_GROUP_SIZE, no platform is found, structs arrive scrambled in the kernel, or timings look impossible. Not for single-source C++; see write-portable-gpu-code-with-sycl-or-kokkos.
license: MIT
metadata:
  subcategory: accelerators
  technologies: opencl, c
  stage: implement
  level: mid
  environment: any
  tools: clinfo, oclgrind, pocl
  outputs: host program, kernels, device capability checks, profiling numbers
  related: write-portable-gpu-code-with-sycl-or-kokkos, profile-gpu-compute-workloads, bind-native-libraries-with-ffi, design-stable-c-abi-libraries
  version: '1.0'
  provenance: original
---

# Write OpenCL programs

End state: the program selects a device by capability, reports real compiler errors, and gives verified results on at least two vendors' drivers.

## Workflow

1. **List platforms and devices with `clinfo`.** Error -1001 means the loader found no driver: the vendor's ICD file is missing (on Linux, under `/etc/OpenCL/vendors`), which is common in containers.
2. **Select by required features**, checking each one explicitly: memory size, `CL_DEVICE_DOUBLE_FP_CONFIG` not zero for `double`, and the OpenCL C features you use. In OpenCL 3.0 most 2.x features are optional, so the version number alone tells you little.
3. **Always fetch the build log.** `CL_BUILD_PROGRAM_FAILURE` (-11) carries no detail:

   ```c
   cl_int err = clBuildProgram(prog, 1, &dev, "-cl-std=CL1.2", NULL, NULL);
   if (err != CL_SUCCESS) {
       size_t n = 0;
       clGetProgramBuildInfo(prog, dev, CL_PROGRAM_BUILD_LOG, 0, NULL, &n);
       char *log = malloc(n);
       clGetProgramBuildInfo(prog, dev, CL_PROGRAM_BUILD_LOG, n, log, NULL);
       fprintf(stderr, "%s\n", log);
       free(log);
   }
   ```

   Pass `-cl-std` explicitly. Without it the compiler uses the highest OpenCL C 1.x version the device supports, and 2.x or 3.0 syntax is rejected.
4. **Query limits after building**: `CL_KERNEL_WORK_GROUP_SIZE` depends on the compiled kernel's register use and can be lower than the device maximum. Round the global size up to a multiple of the local size and guard the extra items in the kernel.
5. **Move data with the memory model in mind.** On integrated GPUs, map buffers made with `CL_MEM_ALLOC_HOST_PTR` instead of copying. On discrete GPUs, use explicit writes and keep data resident.
6. **Cache binaries**, keyed by device name, driver version and source hash. Always fall back to source when loading fails.

## Pitfalls

- **`float3` occupies 16 bytes**, not 12. A host struct with three floats is misread. Use `cl_float3` on the host, or packed arrays with `vload3`.
- **`size_t`, `bool` and pointers are not allowed as kernel argument value types** or inside shared structs, because their size can differ between host and device. Use fixed-width types.
- **Local size NULL lets the driver choose.** With a prime or odd global size it may pick 1, which is dramatically slow. Pad the global size.
- **`clSetKernelArg` is not thread-safe on a shared kernel object.** Create one kernel object per host thread.
- **Commands are only queued.** Without `clFlush` or `clFinish`, some drivers delay submission until the next blocking call, and an event you poll never completes.
- **Barriers must be reached by all items** in the work-group, or by none; a barrier inside a data-dependent branch hangs only on some devices.
- **Unreleased events and buffers** accumulate in loops and show up as slow growth on the host.

## Verify

- Profile with a queue created with `CL_QUEUE_PROFILING_ENABLE`, subtracting `CL_PROFILING_COMMAND_START` from `CL_PROFILING_COMMAND_END`. Host timers around the enqueue call measure only queueing.
- Run the kernels under Oclgrind, which simulates a device and reports out-of-bounds accesses and data races.
- Use PoCL as a CPU device in CI, so every commit is compiled and executed by a second implementation.
- Compare output with a scalar C reference for global sizes of 1, a prime, and a multiple of the work-group.

## References

- [OpenCL API specification](https://registry.khronos.org/OpenCL/specs/unified/html/OpenCL_API.html)
- [OpenCL C language specification](https://registry.khronos.org/OpenCL/specs/unified/html/OpenCL_C.html)
- [Oclgrind](https://github.com/jrprice/Oclgrind)
