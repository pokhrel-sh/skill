---
name: diagnose-heap-fragmentation
description: Tell heap fragmentation apart from leaks, allocator caching and non-heap memory in native processes, then fix the cause. Use when RSS stays high after load drops, live heap is flat but memory climbs over days, malloc_trim releases a surprising amount, or a large allocation fails with plenty free. Not for finding retained objects; see profile-heap-growth.
license: MIT
metadata:
  subcategory: memory
  technologies: c, c++, rust, glibc, jemalloc
  stage: debug
  level: senior
  environment: linux
  tools: gdb, jemalloc statistics, heaptrack
  outputs: memory breakdown, identified cause, fix
  related: choose-and-tune-malloc-implementations, understand-virtual-memory-and-rss, profile-heap-growth, build-arena-and-pool-allocators, run-soak-tests
  version: '1.0'
  provenance: original
---

# Diagnose heap fragmentation

End state: RSS is split into live bytes, size-class rounding, allocator-held free pages and non-heap mappings, and the fix targets the biggest of these.

## Workflow

1. **Get the four numbers at the same moment**, at peak and again after the load drops.

   | Quantity | glibc | jemalloc |
   |---|---|---|
   | Live bytes requested by the app | `mallinfo2().uordblks + hblkhd` | `stats.allocated` |
   | Pages holding live objects | not available | `stats.active` |
   | Held by the allocator | `arena + hblkhd` | `stats.resident` |
   | Process RSS | `/proc/$PID/smaps_rollup` | same |

   `mallinfo2` needs glibc 2.33. The older `mallinfo` uses `int` fields and wraps above 2 GiB, a frequent source of nonsense readings. `malloc_info(0, stdout)` prints per-arena XML.

2. **Read the pattern.**
   - Live grows without bound: leak or unbounded cache. Stop here and use heap profiling.
   - RSS far above allocator total: not the heap. Look at thread stacks, mapped files, JIT code or another allocator in the process.
   - `resident` well above `active`: free pages awaiting purge. This is policy, not fragmentation, so tune decay.
   - `active` well above `allocated`: sparse slabs (external fragmentation). A ratio above about 1.3 that persists after load falls is worth work.
   - glibc `fordblks` large while `keepcost` is small: free chunks trapped beneath a live one near the top of the heap.

3. **Test with a purge.** In a staging process, call `malloc_trim(0)`, or `arena.<i>.purge` in jemalloc, and measure RSS again. If most of the gap vanishes, pages were wholly free and only policy kept them. If little changes, live objects are scattered across pages.

4. **Find the pinning allocations.** Look for small long-lived objects allocated *during* a burst: a cache entry, connection record, log buffer or interned string created in the middle of the nightly batch. In jemalloc's `malloc_stats_print` output, the `bins` section with low `util` names the size class. Search the code for that size with a heap profile filtered by it.

5. **Fix at the source, in this order.**
   - Allocate long-lived state before the burst, or in its own arena (jemalloc `arenas.create` plus `MALLOCX_ARENA`).
   - Put burst-lifetime objects in a bump arena released as a whole.
   - Round variable buffers to a few fixed sizes and reuse them.
   - Reduce arena count on glibc, where free space in one arena is useless to threads bound to another.
   - Restart workers after N jobs only as a documented stopgap.

## Pitfalls

- Calling `malloc_stats()` or `malloc_trim()` from a debugger deadlocks if the stopped thread holds an arena lock. Expose a signal-safe trigger flag or an admin endpoint instead.
- glibc trims the main heap automatically only from the top. A single 32-byte chunk at the high end keeps gigabytes below it resident until an explicit `malloc_trim`, which has released interior pages since glibc 2.8.
- `MADV_FREE` keeps lazily freed pages in RSS until the kernel is under pressure. Check `LazyFree` in smaps before concluding that memory was not returned.
- Transparent huge pages make sparse heaps look worse: one live object keeps 2 MiB. Compare `AnonHugePages` with the gap.
- Python, Ruby and the JVM hold their own arenas over malloc; native numbers cannot explain their internal free lists.

## Verify

- Repeat the burst at least five times in a soak run. The RSS plateau after bursts 2 to 5 is level; a staircase means pinning objects remain.
- The `allocated`/`active` gap shrank by about as much as RSS did. If RSS fell and the ratio did not, you changed purging only.
- Watch page faults and p99 latency after the change, since faster purging has a cost.

## References

- [malloc_info(3)](https://man7.org/linux/man-pages/man3/malloc_info.3.html)
- [malloc_trim(3)](https://man7.org/linux/man-pages/man3/malloc_trim.3.html)
- [jemalloc statistics](https://jemalloc.net/jemalloc.3.html#stats.active)
