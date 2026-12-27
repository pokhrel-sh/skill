---
name: interpret-hardware-performance-counters
description: Use perf stat and top-down analysis to decide whether hot code is limited by memory, branches, the front end or instruction count. Use when a flame graph shows a hot loop that looks already optimal, when IPC is low, when code is slower on a different CPU, or when perf prints "<not supported>" or a percentage beside each event. Not for cache-friendly data layout itself; see optimize-cpp-cache-locality.
license: MIT
metadata:
  subcategory: cpu
  technologies: perf, x86, arm
  stage: optimize
  level: staff
  environment: linux
  tools: perf, toplev
  outputs: bottleneck class, counter table before and after
  related: profile-cpu-with-flame-graphs, optimize-cpp-cache-locality, analyze-memory-bandwidth-limits, write-portable-simd-code, benchmark-numerical-kernels-rigorously
  version: '1.0'
  provenance: original
---

# Interpret hardware performance counters

The question is which of four things to fix: fewer instructions, better memory access, predictable branches or smaller code. Counters answer it only as ratios, for a region that already dominates the profile.

## Baseline

```bash
perf stat -r 10 -e cycles,instructions,branches,branch-misses,cache-references,cache-misses,task-clock -- ./bench
```

Keep the table with the CPU model and kernel version. `-r 10` prints the run-to-run variation; a later difference must exceed it.

## Workflow

1. **Check that counters can be trusted.**
   - `<not supported>`: most virtual machines hide the PMU. Use bare metal or an instance type that exposes it.
   - A percentage such as `(49.8%)` at the end of a line: more events were requested than counters exist, and the value is scaled from partial time. Ask for fewer events per run.
2. **Classify top-down** rather than guessing from cache misses:

   ```bash
   perf stat -M TopdownL1 -- ./bench      # Intel
   perf stat -M PipelineL1 -- ./bench     # AMD Zen 4
   ```

   | Dominant class | Meaning | Usual fix |
   |---|---|---|
   | Retiring | Useful work; the CPU keeps up | Fewer instructions: algorithm, SIMD |
   | Backend, memory | Waiting for data | Layout, blocking, smaller types, prefetch |
   | Backend, core | Execution ports or long operations | Avoid division, break dependency chains |
   | Bad speculation | Mispredicted branches | Branchless code, sort or partition the data |
   | Frontend | Instruction delivery | Smaller hot code, PGO, less inlining |

3. **Drill into that class only**, one level at a time, with `toplev -l2` from pmu-tools or the next metric group.
4. **Locate it**: `perf record -e cycles:pp` and `perf annotate`. The `:pp` modifier asks for precise attribution; without it the blame lands a few instructions late.
5. **Change, then rerun the identical command.**

## Reading the ratios

- **IPC** is not a score. Vectorised code retires fewer, heavier instructions, so IPC may fall while runtime improves. A spin loop has excellent IPC. Judge by time.
- **Misses per thousand instructions** compare across versions better than miss rate. The rate falls if you add useless hits.
- The generic `cache-misses` event usually means last-level misses, and its exact definition varies by CPU. Do not compare it across vendors.
- **Branch misses** cost roughly 15 to 20 cycles each on current cores. Multiply by the count to see whether they can explain the lost time.

## Pitfalls

- **Whole-process counts dilute the loop** with start-up and input parsing. Use a benchmark that repeats the region, or `perf stat -D` to delay counting.
- **Frequency changes** separate cycles from seconds. Report both, and `task-clock`.
- **Hyper-threads share the core's resources.** A busy sibling shows up as backend-bound time you did not cause.
- **Hybrid laptops** report separate values for performance and efficiency cores. Pin with `taskset`.
- **Bandwidth saturation** looks like latency in level one. If all cores slow down together, check memory bandwidth first.

## Verify

- The class you targeted shrank, elapsed time fell beyond the `-r` variation, and instructions did not grow enough to cancel it.
- Predicted saving (events times cost) and measured saving agree within a factor of two.
- The result holds on the production CPU model, not only on the development machine.

## References

- [perf-stat manual](https://man7.org/linux/man-pages/man1/perf-stat.1.html)
- [pmu-tools: toplev manual](https://github.com/andikleen/pmu-tools/wiki/toplev-manual)
- [perf wiki: tutorial](https://perfwiki.github.io/main/tutorial/)
