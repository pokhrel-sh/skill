---
name: apply-roofline-model
description: Place kernels on a roofline built from measured peak compute and bandwidth to decide which optimisation can pay off and how much. Use when unsure whether to vectorise, block for cache or stop, when a kernel reaches 5% of peak and someone asks if that is bad, or when comparing CPU and GPU suitability. Not for diagnosing a single saturated loop; see analyze-memory-bandwidth-limits.
license: MIT
metadata:
  subcategory: shared-memory
  technologies: likwid, intel advisor, linux
  stage: optimize
  level: senior
  environment: linux
  tools: likwid-bench, likwid-perfctr, intel advisor
  outputs: roofline plot, kernel placement table, optimisation decision
  related: analyze-memory-bandwidth-limits, analyze-compiler-autovectorization, profile-gpu-compute-workloads, benchmark-numerical-kernels-rigorously, write-portable-simd-code
  version: '1.0'
  provenance: original
---

# Apply the roofline model

End state: each hot kernel has a measured intensity and performance, a stated ceiling, and a decision to optimise, restructure or leave alone.

## Workflow

1. **Measure the ceilings; do not copy them from the datasheet.** `likwid-bench -a` lists microbenchmarks for your CPU. Run a peak-FLOPS kernel matching your precision and vector width, and a bandwidth kernel with a working set several times the last-level cache. Use the same threads, pinning and frequency settings as the application.
2. **Compute the balance point**: peak FLOP/s ÷ bandwidth. Kernels with fewer FLOPs per byte than that cannot reach peak whatever you do.
3. **Measure each kernel** with counters around the region:
   - work W: floating-point operations executed,
   - traffic Q: bytes exchanged with main memory,
   - time T.
   Then intensity = W / Q and performance = W / T.
4. **Plot on log-log axes**, marker size proportional to share of runtime. Tuning a kernel far under the roof but at 2% of runtime is a waste.
5. **Decide from the position:**

   | Position | Meaning | Action |
   |---|---|---|
   | On the sloped part, near it | Memory traffic is the limit | Raise intensity: fuse loops, block, cut data |
   | Well under the slope | Bandwidth is not even reached | Fix latency, NUMA placement, or threading |
   | Under the flat part | In-core inefficiency | Vectorise, use FMA, break dependency chains, balance adds and multiplies |
   | Touching the flat part | Done | Change the algorithm or the hardware |

6. **Add lower ceilings to explain gaps**: scalar, no FMA, single-socket bandwidth. A kernel sitting right on the "scalar" line names its own fix.

For one-command collection on Intel CPUs: `advisor --collect=roofline --project-dir=./adv -- ./app`.

## Worked example

A double-precision triad `a[i] = b[i] + s*c[i]` performs 2 FLOPs and moves 32 bytes including the write-allocate, so its intensity is 0.0625. On a machine with 100 GB/s its bound is 6.25 GFLOP/s, even if the peak is 2,000. Reaching 6 there is excellent, although it is 0.3% of peak.

## Pitfalls

- **Comparing with peak instead of the bound at the kernel's intensity** is how healthy sparse solvers get labelled slow.
- **Classical and cache-aware rooflines use different traffic.** The original counts bytes to memory, so blocking moves the point right. Advisor's cache-aware plot counts bytes requested by the core, and there the point only moves up. Never mix points from the two.
- **Counters count what ran.** Vector instructions with masked-off lanes are counted at full width on Intel, and speculative recomputation inflates W. Cross-check with a hand count for one kernel.
- **Peak frequency under heavy AVX load is lower** than the nominal turbo. Measured ceilings already include this; calculated ones do not.
- **Integer, graph and hash workloads have no FLOPs.** Use operations per byte of your own definition, or another method.

## Verify

- Counter-based W and Q agree with a hand count of a simple kernel within about 10%.
- No kernel lies above its roof. If one does, the ceiling run or the traffic count is wrong.
- After an optimisation, re-measure and draw the arrow. It should move in the predicted direction, and the runtime share must drop with it.

## References

- [Roofline: An Insightful Visual Performance Model](https://dl.acm.org/doi/10.1145/1498765.1498785)
- [likwid-bench](https://github.com/RRZE-HPC/likwid/wiki/likwid-bench)
- [Intel Advisor: CPU roofline from the command line](https://www.intel.com/content/www/us/en/docs/advisor/user-guide/2025-1/run-cpu-roofline-perspective-from-command-line.html)
