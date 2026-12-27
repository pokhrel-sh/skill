---
name: profile-heap-growth
description: Determine why a process's memory keeps rising by separating leaks, unbounded caches, fragmentation and normal warm-up, then find the retaining path. Use when memory climbs until a restart or OOM kill, when heap graphs look flat but RSS grows, when comparing two heap snapshots, or when a leak only shows in production. Not for shrinking stable usage; see reduce-memory-footprint.
license: MIT
metadata:
  subcategory: memory
  technologies: jemalloc, heaptrack, tracemalloc, pprof
  stage: debug
  level: senior
  environment: any
  tools: heap profiler, pmap, heaptrack
  outputs: growth classification, retaining path, slope before and after
  related: diagnose-unexplained-memory-growth, find-nodejs-memory-leaks, diagnose-jvm-memory-with-heap-dumps, reduce-memory-footprint, run-soak-tests
  version: '1.0'
  provenance: original
---

# Profile heap growth

First decide which layer grows. Hunting for objects in a heap that is not growing is the most common way to lose a week here.

## Baseline

Plot three lines over the same hours: resident memory, the runtime's live heap **after** a full collection, and requests served. Record the slope in MB per hour and in bytes per request.

| Live heap | RSS | Meaning |
|---|---|---|
| Rises | Rises | Objects are retained: leak or unbounded cache |
| Flat | Rises | Native memory, fragmentation, thread stacks or mapped files |
| Flat | Flat after hours | Warm-up. No fault |
| Sawtooth, floor rises | Rises | Leak, partly hidden by collection cycles |

Growth per request points to request state. Growth per hour at constant traffic points to timers, reconnects or metrics.

## Workflow

1. **Reproduce with a repeated action.** Run the suspect operation 1,000 times, force a collection, snapshot; repeat twice. Discard the first interval, because it contains lazy initialisation. Counts that rise by exactly 1,000 or a multiple identify the leak.
2. **Compare snapshots by growth**, never one snapshot by size:

   ```python
   import gc
   import tracemalloc

   tracemalloc.start(15)
   run(1000)
   gc.collect()
   before = tracemalloc.take_snapshot()
   run(1000)
   gc.collect()
   for stat in tracemalloc.take_snapshot().compare_to(before, "traceback")[:10]:
       print(stat, *stat.traceback.format(), sep="\n")
   ```

   In Go: `go tool pprof -sample_index=inuse_space -base old.pb.gz new.pb.gz`.
3. **Follow the retaining path**, not the allocation site. The allocation says who made the object; the path from a root (static map, listener list, thread-local, closure) says who refuses to let go.
4. **For native growth**, use `heaptrack` in test, or jemalloc built with profiling in production (`MALLOC_CONF=prof:true,lg_prof_sample:19`), and diff dumps with `jeprof --base`.
5. **Fix by bounding**: maximum size plus expiry on caches, weak references for listeners, explicit removal in the same scope as registration.

## Decisions

- A cache with no limit is a leak even if each entry is legitimate. Give it a byte limit, not an entry count, when entry sizes vary widely.
- If fragmentation is confirmed (allocator reports far more resident than allocated), try jemalloc or `MALLOC_ARENA_MAX=2` before changing code.
- A scheduled restart is acceptable as a stopgap once the slope is known. Log it as debt with a date.

## Pitfalls

- **Taking a heap dump pauses the process** and needs disk roughly equal to the heap. Remove the instance from the load balancer first. Dumps contain user data, so handle them like a database backup.
- **Runtimes keep freed memory.** RSS staying high after a spike is not growth. Check that the next spike of the same size reuses it.
- **Page cache in container metrics**: `memory.current` includes it. Use the working set or `anon` from `memory.stat`.
- **High-cardinality metric labels** are a leading cause of "leaks" in otherwise clean services.

## Verify

- The slope before and after, over at least the time that previously showed 20% growth. A flat hour proves nothing for a weekly leak.
- The repeated-action test shows zero net objects for the fixed type, and stays in the test suite.
- Cache hit rate remains acceptable at the new limit.

## References

- [Python tracemalloc](https://docs.python.org/3/library/tracemalloc.html)
- [jemalloc: heap profiling](https://github.com/jemalloc/jemalloc/wiki/Use-Case%3A-Heap-Profiling)
- [heaptrack](https://github.com/KDE/heaptrack)
