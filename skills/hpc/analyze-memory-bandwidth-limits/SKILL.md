---
name: analyze-memory-bandwidth-limits
description: Determine whether code is limited by memory bandwidth, latency or compute, using STREAM, thread sweeps and memory-controller counters. Use when adding cores stops helping, when vectorising a loop changed nothing, when buying hardware for a stencil or sparse workload, or when STREAM reports far less than the datasheet. Not for ranking kernels against a ceiling; see apply-roofline-model.
license: MIT
metadata:
  subcategory: shared-memory
  technologies: stream, likwid, c, linux
  stage: optimize
  level: senior
  environment: linux
  tools: stream, likwid-perfctr, perf, dmidecode
  outputs: bandwidth ceiling, saturation curve, bottleneck verdict
  related: apply-roofline-model, optimize-for-numa, optimize-cpp-cache-locality, interpret-hardware-performance-counters, parallelize-loops-with-openmp
  version: '1.0'
  provenance: original
---

# Analyse memory bandwidth limits

End state: a verdict backed by three independent numbers: what the hardware can deliver, what your code draws, and how the code reacts when each resource changes.

## Workflow

### 1. Establish the ceiling

- **Theoretical**: channels × transfer rate × 8 bytes per socket. Count the populated channels with `sudo dmidecode -t memory`. A half-populated server is a common reason for "slow CPUs".
- **Achievable**: run STREAM. Each array must be at least four times the total last-level cache, and the default of 10 million elements is too small for current servers.

  ```bash
  gcc -O3 -march=native -fopenmp -mcmodel=medium -DSTREAM_ARRAY_SIZE=400000000 -DNTIMES=20 stream.c -o stream
  OMP_PROC_BIND=spread OMP_PLACES=cores ./stream
  ```

  On x86-64, static arrays this large do not link without `-mcmodel=medium`.
- **Curve**: repeat for 1, 2, 4 and more threads. Bandwidth usually flattens well before all cores are used; the thread count at the knee is the useful maximum for bandwidth-bound loops.

STREAM counts only the bytes the source names. An ordinary store first reads the line from memory (write-allocate), so Copy really moves 24 bytes per iteration where STREAM reports 16, and Triad 32 instead of 24. Controller counters therefore show up to 1.5x more, unless the compiler used non-temporal stores.

### 2. Measure the application

- Actual traffic: `likwid-perfctr -C 0-15 -g MEM ./app` reads the memory-controller counters. Compare with the STREAM value for the same threads.
- Latency test: needed parallelism = bandwidth × latency ÷ 64 bytes. At 100 GB/s and 100 ns this is about 156 cache lines in flight. Pointer chasing keeps one per core and never approaches the limit.

### 3. Read the reactions

| Experiment | Bandwidth-bound | Latency-bound | Compute-bound |
|---|---|---|---|
| Lower the core frequency 20% | Barely changes | Small change | Slows about 20% |
| Run half the threads | Nearly the same speed | About half | About half |
| Shrink data to fit in cache | Large speedup | Large speedup | Little change |
| Second copy on the other socket | Both keep their speed | Both keep it | Both keep it |
| Second copy on the same socket | Both slow | Little change | Little change if cores are free |

### 4. Fix by verdict

- *Bandwidth*: move fewer bytes. Fuse loops, block for cache, drop unused fields, use narrower types or indexes. Use non-temporal stores for large write-only output, never for data read again soon.
- *Latency*: batch lookups, prefetch, flatten linked structures.
- *Compute*: vectorise; memory is not your problem.

## Pitfalls

- **100% CPU utilisation says nothing.** A core stalled on memory counts as busy.
- **Vectorising a bandwidth-bound loop** gives no gain and leads people to blame the compiler.
- **Unpinned STREAM runs** measure the scheduler. Report the best and the spread.
- **Cloud instances** share controllers with neighbours, and virtual machines usually hide the counters. Run the curve at several times of day.

## Verify

- The verdict is supported by at least two rows of the reaction table plus the measured traffic.
- After the fix, bytes per iteration from the counters dropped by the predicted amount, and time followed.
- Store the STREAM curve with the machine description, so the next person compares against the same hardware.

## References

- [STREAM reference and run rules](https://www.cs.virginia.edu/stream/ref.html)
- [LIKWID performance groups and counters](https://github.com/RRZE-HPC/likwid/wiki/likwid-perfctr)
- [What Every Programmer Should Know About Memory](https://www.akkadia.org/drepper/cpumemory.pdf)
