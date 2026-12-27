---
name: debug-cuda-correctness
description: Track down wrong results, races and crashes in CUDA kernels with Compute Sanitizer, cuda-gdb and targeted experiments. Use when a kernel gives different output each run, fails with cudaErrorIllegalAddress or Xid messages, works only with CUDA_LAUNCH_BLOCKING=1, or an error is reported by an innocent later call. Not for slow kernels; see profile-gpu-compute-workloads.
license: MIT
metadata:
  subcategory: accelerators
  technologies: cuda, c++, nvidia
  stage: debug
  level: senior
  environment: linux
  tools: compute-sanitizer, cuda-gdb, nvidia-smi
  outputs: root cause, fix, sanitizer job in ci
  related: profile-gpu-compute-workloads, manage-cuda-host-device-transfers, debug-data-races, find-memory-bugs-with-sanitizers, debug-gpu-crashes-and-device-lost
  version: '1.0'
  provenance: original
---

# Debug CUDA correctness

End state: the faulting line and thread are known, the fix is explained by a mechanism, and a sanitizer run guards against its return.

## Workflow

1. **Locate the failing launch.** Kernel launches are asynchronous, so the error surfaces at some later API call. Rerun with `CUDA_LAUNCH_BLOCKING=1` and check the return code of every call. An illegal address leaves the context unusable; restart the process rather than trying to continue.
2. **Read a behaviour change under blocking as evidence.** If the bug disappears, suspect ordering: a missing event between streams, a host buffer reused before an asynchronous copy ends, or a `cudaFree` that is too early.
3. **Build with line information, keeping optimisation:**

   ```bash
   nvcc -O3 -lineinfo -Xcompiler -rdynamic -o app app.cu
   ```

   `-G` disables device optimisation and often hides the race you are chasing.
4. **Run the tools in this order.** The later ones do no memory access checking and mislead on code that has invalid accesses.

   ```bash
   compute-sanitizer --tool memcheck --padding 32 --leak-check full ./app
   compute-sanitizer --tool initcheck ./app
   compute-sanitizer --tool racecheck ./app
   compute-sanitizer --tool synccheck ./app
   ```

5. **Narrow with `--kernel-name`** when the run is too slow, and shrink the input to the smallest failing size.
6. **For a crash only in production**, enable GPU core dumps and open the file in cuda-gdb with `target cudacore FILE`.

## What each tool cannot see

| Tool | Blind spot |
|---|---|
| memcheck | An overflow landing in the next allocation, unless `--padding` separates them (the default is 0) |
| racecheck | Global memory. It covers shared memory only, so two blocks writing one global address go unreported |
| initcheck | Shared memory by default; add `--initcheck-address-space all` |
| All | Stream-ordered allocator misuse, unless memcheck runs with `--track-stream-ordered-races all` |

For suspected global-memory races, write an atomic counter per output element and assert that each is written once, or run with a permuted block order and compare.

## Pitfalls

- **A host pointer dereferenced on the device works on some machines.** With full unified memory support, ordinary `malloc` memory is reachable from kernels. The same binary faults elsewhere.
- **Lambdas inside member functions capture `this`**, a host pointer. Copy members to locals before the lambda.
- **`__syncthreads()` in a branch that only some threads take** is undefined. It may appear to work on one architecture and hang on the next.
- **`atomicAdd` on floats is correct but unordered**, so sums differ between runs. Decide on a tolerance, or use integers or a fixed-order reduction, before hunting a race that does not exist.
- **Integer overflow in index arithmetic**: `int` products of dimensions wrap past 2^31 elements and turn into plausible negative offsets.
- **Hardware or driver faults exist.** Check `dmesg` for Xid codes, and try a second GPU before a week of debugging.

## Verify

- All four tools report `ERROR SUMMARY: 0 errors` on the original failing input.
- Add `--error-exitcode 1` in CI. The default exit code is 0 even when errors are found, so an unconfigured job always passes.
- Results are stable, or within the agreed tolerance, over 100 runs with blocking launches both on and off.
- Compare against a CPU reference on sizes around the block and warp boundaries (31, 32, 33 and 0).

## References

- [Compute Sanitizer user manual](https://docs.nvidia.com/compute-sanitizer/ComputeSanitizer/index.html)
- [CUDA environment variables](https://docs.nvidia.com/cuda/cuda-programming-guide/05-appendices/environment-variables.html)
- [CUDA-GDB](https://docs.nvidia.com/cuda/cuda-gdb/index.html)
