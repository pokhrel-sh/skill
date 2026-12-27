---
name: reduce-memory-footprint
description: Lower the stable memory use of a process or fleet by changing data representation, sharing pages and sizing pools. Use when each instance needs too much RAM, when many workers per host multiply usage, when a dataset takes several times its on-disk size in memory, or when a smaller instance type or container limit is the goal. Not for usage that climbs over time; see profile-heap-growth.
license: MIT
metadata:
  subcategory: memory
  technologies: python, java, cpp, linux
  stage: optimize
  level: senior
  environment: any
  tools: smaps_rollup, heap profiler
  outputs: memory breakdown, new representation, per-instance memory before and after
  related: profile-heap-growth, understand-virtual-memory-and-rss, choose-and-tune-malloc-implementations, optimize-applications-for-limited-hardware, optimize-cpp-cache-locality
  version: '1.0'
  provenance: original
---

# Reduce memory footprint

Spend effort in proportion to a breakdown: which bytes are data, which are overhead per object, and which are slack nobody uses.

## Baseline

Measure peak and steady state after the same scenario, using the right metric:

```bash
grep -E '^(Rss|Pss|Private_Dirty|Swap):' /proc/$PID/smaps_rollup
```

- **PSS** divides shared pages among the processes using them, so it adds up correctly across workers. Summing RSS counts shared libraries once per worker.
- **Private_Dirty** is what one more instance really costs.

Then compute overhead: live bytes divided by raw data bytes (rows times field widths). A ratio of 5 to 10 is common for lists of dictionaries, and is the opportunity.

## Workflow

1. **Load less.** Select columns, filter at the source, stream in chunks. This beats every encoding trick.
2. **Change the shape of the large collections**:
   - Many small objects to columns or arrays. In CPython an instance with three small-integer attributes took about 104 bytes including its list slot; with `__slots__` 64; as three 32-bit array columns it is 12.
   - Repeated strings to an interned table or category codes.
   - Hash maps built once and then read to sorted arrays or a perfect hash.
   - 64-bit identifiers to 32-bit indices when there are fewer than four billion.
3. **Order struct fields from large to small** in C, C++ and Go to remove padding, and check with `pahole` or `unsafe.Sizeof`.
4. **Share between processes.** Load read-only data before forking so workers share pages, or map a file. In CPython call `gc.freeze()` before the fork. Even so, reference counts write to pages and gradually un-share them, so keep big data outside Python objects.
5. **Shrink the slack**: thread count times stack touched, connection buffers, oversized pools, read-ahead caches and duplicate caches in each worker.
6. **Tune the allocator last.** glibc may create up to eight arenas per core on 64-bit; `MALLOC_ARENA_MAX=2` often returns memory in thread-heavy services, at some cost in contention.

## Decisions

- **Compress in memory** when data is read rarely, or decoding a block costs less than a cache miss on it.
- **Smaller precision** (`float32`, fixed point) only after computing the error on real outputs.
- **Fewer workers with threads** instead of many processes, if the runtime allows parallelism.
- **Move it out** to SQLite, a memory-mapped file or a shared cache once it is larger than the working set of one request.

## Pitfalls

- **Transient peaks set the limit.** Loading, sorting or serialising can briefly hold two or three copies. Track the high-water mark (`VmHWM` in `/proc/PID/status`), not the average.
- **JVM heap is not process memory.** Metaspace, code cache, thread stacks and direct buffers come on top; `jcmd PID VM.native_memory summary` lists them when tracking is enabled.
- **Trimming the heap below its working set** trades memory for collection time. Watch GC share.
- **Pandas `object` columns** hide string sizes unless you ask with `memory_usage(deep=True)`.

## Verify

- PSS and peak per instance before and after, with the identical dataset and scenario.
- Throughput and p99 at equal load did not regress beyond the agreed amount.
- Run at the new limit with about 20% headroom for a day that includes the largest job.
- Results are identical on a checksum of outputs, in particular after precision or encoding changes.

## References

- [Linux /proc smaps documentation](https://docs.kernel.org/filesystems/proc.html)
- [Python gc.freeze](https://docs.python.org/3/library/gc.html#gc.freeze)
- [glibc malloc tunables](https://sourceware.org/glibc/manual/latest/html_node/Memory-Allocation-Tunables.html)
