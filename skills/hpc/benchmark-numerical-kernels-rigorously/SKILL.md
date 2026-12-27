---
name: benchmark-numerical-kernels-rigorously
description: Benchmark BLAS calls, stencils, FFTs and hand-written kernels so the numbers are reproducible and mean what they claim. Use when two libraries or compilers are compared, when results swing between runs, when a kernel reports impossible GFLOP/s, or when a speedup vanishes inside the application. Not for services or general microbenchmarks; see design-trustworthy-benchmarks.
license: MIT
metadata:
  subcategory: measurement
  technologies: c++, blas, fftw, linux
  stage: test
  level: senior
  environment: linux
  tools: google benchmark, perf, numactl
  outputs: benchmark harness, size sweep, environment record, conclusion with uncertainty
  related: design-trustworthy-benchmarks, apply-roofline-model, measure-parallel-scaling, use-mixed-precision-safely, analyze-compiler-autovectorization
  version: '1.0'
  provenance: original
---

# Benchmark numerical kernels rigorously

End state: a size sweep with uncertainty, correct output confirmed for every timed variant, and an environment record that lets someone else explain a difference.

## Control the machine

```bash
lscpu; uname -r; cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
numactl --physcpubind=2 --localalloc ./bench
```

- Set the thread count of **every** library, or one side runs on all cores without telling you.
- Fix the frequency if you may. Otherwise record it, because long vector code runs at lower clocks than scalar code, and the first milliseconds run at higher ones.
- Check which code path ran. `OPENBLAS_VERBOSE=2` prints the detected core type, and `MKL_VERBOSE=1` prints each call with its size and time. A library that falls back to a generic kernel on an unfamiliar CPU looks like a slow library.

## Workflow

1. **Write the question as a comparison with a size range**: "for n from 16 to 4,096, double, one core, is A faster than B?"
2. **Sweep sizes, including awkward ones.** Use 1,023, 1,024 and 1,025, not only powers of two. A leading dimension that is a large power of two maps columns onto the same cache sets and can cut performance severely. Treat this as a finding about padding, not as noise.
3. **Cover the regimes**: in L1, L2, last level, and memory. State warm or cold caches. For cold runs, touch another buffer larger than the last level between repetitions.
4. **Repeat until each sample lasts well over timer resolution**, take 20 or more samples, and report the median with quartiles. For a deterministic kernel on a quiet machine, the minimum is also informative; the mean is not.
5. **Interleave variants** (A, B, A, B) instead of all A and then all B, so thermal drift hits both.
6. **Keep the compiler honest.** Consume results with `benchmark::DoNotOptimize`, and call kernels through a separate translation unit, so that constant sizes are not folded in.
7. **Validate each run's output**: relative residual or comparison with a reference, scaled by machine epsilon and n.

## Reporting

- Give time first. GFLOP/s is a derived number that needs a stated operation count: `2n^3` for a matrix product, and `5 N log2 N` by convention for a complex FFT, whatever the algorithm truly executes.
- Compare with the bound for that kernel and size, not only with the other variant. Two implementations at 10% of the bound are both poor.
- Quote compiler, flags, library versions, CPU model, memory configuration and pinning.

## Pitfalls

- **Impossible speed** means the work was removed or the operation count is wrong. Check the assembly for the loop.
- **Input values matter.** All-zero matrices, or data decaying into subnormals, change timing by large factors. Use values from the real application, or random ones of normal magnitude.
- **First-touch and page faults** land in the first repetition. Initialise buffers before timing, with the same threads.
- **Planning and packing costs**: FFTW planning or BLAS packing may dominate a single call. Measure it apart, and include it if the application pays it each time.
- **A microbenchmark win that vanishes in the application** usually had the whole cache to itself. Time the kernel in place before claiming the gain.

## Verify

- A versus A: run the same binary as both variants. The reported difference is your noise floor; ignore any claim smaller than it.
- Rerun on another day after a reboot. Medians agree within the stated spread.
- Cycles from `perf stat` divided by time equal the frequency you believe you ran at.
- A colleague reproduces the table from the repository without asking a question.

## References

- [Google Benchmark user guide](https://github.com/google/benchmark/blob/main/docs/user_guide.md)
- [OpenBLAS runtime variables](https://github.com/OpenMathLib/OpenBLAS/blob/develop/docs/runtime_variables.md)
- [Scientific Benchmarking of Parallel Computing Systems (Hoefler, Belli)](https://spcl.inf.ethz.ch/Publications/.pdf/hoefler-scientific-benchmarking.pdf)
