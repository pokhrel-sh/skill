---
name: parallelize-loops-with-openmp
description: Parallelise CPU loops with OpenMP correctly and prove the speedup, covering data sharing, reductions, schedules, affinity and false sharing. Use when a parallel for gives wrong or varying results, runs slower than serial, stops scaling after a few threads, or segfaults only with threads enabled. Not for page placement across sockets; see optimize-for-numa.
license: MIT
metadata:
  subcategory: shared-memory
  technologies: openmp, c, c++, fortran
  stage: optimize
  level: mid
  environment: linux
  tools: perf, gcc, clang
  outputs: parallel loop, thread sweep, correctness tests
  related: optimize-for-numa, analyze-memory-bandwidth-limits, measure-parallel-scaling, debug-data-races, write-portable-simd-code
  version: '1.0'
  provenance: original
---

# Parallelise loops with OpenMP

End state: results that match the serial code within a stated tolerance, plus a thread sweep showing where scaling stops and why.

## Baseline

Time the serial build compiled **without** the OpenMP flag, at full optimisation, taking the median of several runs. Comparing against the parallel build with one thread hides overhead. Record time per loop, not per program: a loop at 60% of runtime caps speedup at 2.5x.

## Workflow

1. **Prove iterations independent.** Look for writes through indirect indexes, shared scratch buffers, `static` locals and calls to non-reentrant functions such as `rand`.
2. **Write `default(none)`** and list every variable. The compiler then reports each one you had not thought about. Remember that `private` copies start uninitialised; use `firstprivate` to keep the value.
3. **Use `reduction` instead of `critical` or `atomic` for accumulation.** Since OpenMP 4.5 it also takes array sections: `reduction(+:hist[0:n])`.
4. **State the schedule.** Without the clause the default is implementation-defined.

   | Iteration cost | Schedule |
   |---|---|
   | Uniform | `static` |
   | Varies smoothly, such as triangular loops | `static, k` with a small k, or `guided` |
   | Unpredictable | `dynamic, k`, with k large enough that a chunk takes tens of microseconds |

   `dynamic` without a chunk size means 1, which turns the shared counter into the bottleneck for cheap bodies.
5. **Parallelise the outermost suitable loop**, and open one `parallel` region around several `for` constructs instead of re-forking.
6. **Pin threads**, then check the result rather than trusting it:

   ```bash
   export OMP_PLACES=cores OMP_PROC_BIND=close OMP_DISPLAY_AFFINITY=true
   for t in 1 2 4 8 16; do OMP_NUM_THREADS=$t ./app; done
   ```

## Pitfalls

- **Forgetting `-fopenmp` compiles silently to serial code.** Print `omp_get_max_threads()` at start-up, or fail the build when `_OPENMP` is undefined.
- **False sharing**: per-thread counters in adjacent array elements bounce one cache line. A local accumulator fixes it; `perf c2c` finds it.
- **A crash only with threads** is often stack size. Large private arrays live on worker stacks, which `ulimit -s` does not control; raise `OMP_STACKSIZE`.
- **Floating-point reductions combine in unspecified order**, so the last digits change between runs and thread counts. Compare with a tolerance, or sum fixed-size blocks in order if you need bitwise repeatability.
- **Nested regions run with one thread by default**, while a threaded BLAS inside your loop may do the reverse and oversubscribe. Set its thread count to 1 there.
- **An exception must not leave the parallel region**; catch inside and rethrow after it.
- **Containers and batch systems** may expose fewer cores than the runtime assumes. Compare the thread count with `nproc`.

## Verify

- Report time, speedup and efficiency for 1 to all physical cores, then with SMT separately.
- Flat scaling with a high measured memory bandwidth means you have hit the memory limit, and no schedule will help.
- Run with 1, 2, 3 and 7 threads and compare numerical output with the serial reference. Odd counts expose chunking assumptions.
- Use a race detector that understands the runtime. ThreadSanitizer with an uninstrumented GCC `libgomp` reports false races; LLVM's Archer tool supplies the missing synchronisation information.

## References

- [OpenMP 5.2: schedule clause](https://www.openmp.org/spec-html/5.2/openmpsu107.html)
- [OpenMP 5.2: thread affinity](https://www.openmp.org/spec-html/5.2/openmpsu97.html)
- [LLVM OpenMP: Archer race detection](https://openmp.llvm.org/)
