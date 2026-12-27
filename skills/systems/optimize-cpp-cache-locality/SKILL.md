---
name: optimize-cpp-cache-locality
description: Reduce cache and TLB misses in C++ hot loops by changing data layout, access order and line sharing. Use when a profile shows time on plain loads, IPC is low, throughput falls once the data outgrows L2 or L3, adding threads makes a loop slower, or perf c2c reports HITM. Not for choosing counters in the first place; see interpret-hardware-performance-counters.
license: MIT
metadata:
  subcategory: memory
  technologies: c++, perf, valgrind
  stage: optimize
  level: senior
  environment: any
  tools: perf, pahole, cachegrind
  outputs: layout change, before and after counter report
  related: interpret-hardware-performance-counters, analyze-memory-bandwidth-limits, write-portable-simd-code, optimize-for-numa, reduce-lock-contention-in-applications
  version: '1.0'
  provenance: original
---

# Optimize C++ cache locality

End state: the hot loop touches fewer cache lines per useful byte, the drop shows in miss counters as well as wall time, and no two threads write to the same line by accident.

## Discover

- Sweep the problem size and plot nanoseconds per element. Steps at the L1, L2 and L3 capacities mean locality is the cost. A flat line means the bottleneck is elsewhere, and layout work will not pay.
- Read the real line size: `getconf LEVEL1_DCACHE_LINESIZE` on Linux, `sysctl hw.cachelinesize` on macOS. Apple silicon reports 128, not 64.
- Print the layout of the hot type with `pahole -C Particle ./app` (needs `-g`). Holes and cold fields inside the first line are the cheapest wins.

## Workflow

1. Baseline with counters, pinned to one core:

   ```bash
   perf stat -r 10 -e cycles,instructions,L1-dcache-load-misses,dTLB-load-misses taskset -c 2 ./bench
   perf mem record ./bench && perf mem report --sort=symbol,mem
   ```

2. Fix **access order** before layout. Interchange loops so the innermost index is contiguous, and merge passes over the same array. It needs no API change.
3. Shrink the element. Order members by size, store 32-bit indices instead of 64-bit pointers, and move rarely read fields into a parallel array (hot/cold split).
4. Convert to structure-of-arrays only if the loop reads a minority of the fields. If it reads nearly all of them, array-of-structs already keeps them on one line, and many separate streams can exceed what the hardware prefetcher tracks.
5. Replace node-based containers on the hot path. `std::unordered_map` and `std::map` cost at least one dependent miss per node, which prefetchers cannot predict; use a sorted vector or an open-addressing table.
6. Block (tile) loops whose reuse distance exceeds L2. Pick the tile so the data of all streams fits in about half of L2, then sweep around that value.
7. If `dTLB-load-misses` stays high after the cache misses fall, back the arrays with huge pages through `madvise(MADV_HUGEPAGE)`.

## False sharing

Confirm it before padding anything:

```bash
perf c2c record -- ./app
perf c2c report --stdio
```

A line with many HITM samples at *different offsets* is false sharing. The same offset is true sharing, and padding cannot help; make the data per-thread. `perf c2c` needs load sampling hardware: PEBS on Intel, IBS on AMD (Zen 3 is unsupported), SPE on Arm.

Pad with a project constant rather than `std::hardware_destructive_interference_size` in a header. Its value depends on compiler and target flags (Apple Clang and GCC use 256 on arm64), so it silently changes struct layout across an ABI. GCC warns about this with `-Winterference-size`.

## Pitfalls

- Padding to 64 on Intel can still show contention, because the L2 spatial prefetcher pulls lines in 128-byte pairs. Try 128 for heavily written counters.
- Strides of exactly 4096 bytes map to the same L1 set, so a power-of-two matrix width can be far slower than width+1. Pad the row stride.
- Software prefetch usually loses on linear scans and wins on pointer chasing only when the next address is known several iterations ahead.
- Cachegrind stopped simulating caches by default in Valgrind 3.21; without `--cache-sim=yes` you get instruction counts only.
- A micro-benchmark over one small array hides the problem. Run it at production working-set size, with the other structures live.

## Verify

- Misses per element fall by roughly the ratio the new layout predicts. If time improves but misses do not, something else changed (often vectorisation), and the explanation is wrong.
- Results are bit-identical to the old layout, or within a stated tolerance if loop order changed floating-point sums.
- For sharing fixes, rerun at 1, 2, 4 and N threads and check that the hot line has left the c2c report.

## References

- [perf-c2c(1)](https://man7.org/linux/man-pages/man1/perf-c2c.1.html)
- [Ulrich Drepper: What every programmer should know about memory](https://people.freebsd.org/~lstewart/articles/cpumemory.pdf)
- [Cachegrind manual](https://valgrind.org/docs/manual/cg-manual.html)
