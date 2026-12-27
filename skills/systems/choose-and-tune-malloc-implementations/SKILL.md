---
name: choose-and-tune-malloc-implementations
description: Select between glibc malloc, jemalloc, TCMalloc and mimalloc for a service and tune arenas, page purging and thread caches. Use when RSS keeps far above live heap in a multithreaded process, malloc locks appear in profiles, MALLOC_ARENA_MAX is suggested, or a preloaded allocator crashes with a page size or static TLS error. Not for proving fragmentation; see diagnose-heap-fragmentation.
license: MIT
metadata:
  subcategory: memory
  technologies: glibc, jemalloc, tcmalloc, mimalloc
  stage: optimize
  level: senior
  environment: linux
  tools: perf, jeprof
  outputs: allocator choice with measurements, tuned configuration
  related: diagnose-heap-fragmentation, understand-virtual-memory-and-rss, build-arena-and-pool-allocators, reduce-memory-footprint, reduce-allocation-rate
  version: '1.0'
  provenance: original
---

# Choose and tune malloc implementations

End state: an allocator chosen on your own workload's peak RSS, throughput and tail latency, with a small number of settings you can justify.

## Decisions

| Situation | Start with |
|---|---|
| Few threads, small static container image | glibc defaults |
| Many threads and RSS well above live bytes on glibc | `MALLOC_ARENA_MAX=2` as a one-variable test, then jemalloc |
| Long-lived service that needs heap profiling in production | jemalloc built with `--enable-prof` |
| Many small objects freed on other threads, easy preload wanted | mimalloc |
| Bazel or C++ build, more threads than cores, very high allocation rate | TCMalloc in per-CPU mode |

Changing allocator is not a fix for a leak. Establish live bytes first.

## Workflow

1. Record peak RSS, p99 latency and CPU under a replay long enough to reach steady state. Allocator differences in RSS often need hours.
2. Try candidates by preload, one at a time, and prove that the preload took effect with `grep -E 'jemalloc|mimalloc' /proc/$PID/maps`. Static binaries and setuid programs ignore it, and musl images need a musl build of the library.
3. Tune only the winner, one setting per run.
4. Link the winner in the build rather than shipping `LD_PRELOAD`, which child processes inherit.

**glibc.** Arenas can grow to 8 per CPU on 64-bit; each secondary arena reserves 64 MiB heaps, visible as rows of 64 MiB anonymous mappings. `MALLOC_ARENA_MAX` trades RSS for lock contention. The mmap threshold is *dynamic*: freeing an mmapped block raises it, up to 32 MiB, after which big buffers land in the heap and stop being returned. Setting `MALLOC_MMAP_THRESHOLD_=131072` pins it.

**jemalloc.** `MALLOC_CONF=narenas:16,dirty_decay_ms:5000`. Defaults are four arenas per CPU, 10 s dirty decay, and no muzzy decay. Purging is driven by allocator activity, so an idle process keeps its dirty pages; enable `background_thread` through `mallctl` after startup, since the manual warns that enabling it from the option string can deadlock during initialisation. Prefixed builds read a different variable: Rust's `tikv-jemallocator` uses `_RJEM_MALLOC_CONF`.

**TCMalloc.** Per-CPU mode needs restartable sequences. glibc 2.35 and later registers rseq itself; if the TCMalloc version you use falls back to per-thread mode, set `GLIBC_TUNABLES=glibc.pthread.rseq=0`. Call `MallocExtension::ProcessBackgroundActions()` from a thread or memory is never released.

**mimalloc.** `MIMALLOC_PURGE_DELAY` (milliseconds) controls how fast pages go back, and `MIMALLOC_SHOW_STATS=1` prints totals at exit.

## Pitfalls

- `<jemalloc>: Unsupported system page size` on arm64 means the build assumed 4 KiB pages and the kernel uses 16 or 64 KiB. Build with `--with-lg-page=16`, which also works on smaller pages.
- `cannot allocate memory in static TLS block` comes from `dlopen`ing jemalloc late. Load it at startup or build it with `--disable-initial-exec-tls`.
- Transparent huge pages set to `always` undo purging: freeing 4 KiB inside a 2 MiB page returns nothing until it is split. Retest with THP at `madvise` before blaming the allocator.
- `nproc` in a container may report host cores, so CPU-derived arena counts can be ten times too high under a CPU quota.
- glibc settings in environment variables are renamed `glibc.malloc.*` tunables in newer documentation; both spellings refer to the same knobs, and tunables for fastbins do nothing in releases that removed fastbins.

## Verify

- `stats.allocated`, `stats.active` and `stats.resident` from `malloc_stats_print` (jemalloc) explain RSS to within a few percent, or you know what else is mapped.
- Compare candidates on the same replay, at the same duration, with RSS sampled every few seconds rather than at the end.
- p99 latency did not regress. Aggressive purging shows up as page faults (`perf stat -e page-faults`) before it shows up in averages.

## References

- [jemalloc manual](https://jemalloc.net/jemalloc.3.html)
- [mallopt(3)](https://man7.org/linux/man-pages/man3/mallopt.3.html)
- [TCMalloc tuning](https://github.com/google/tcmalloc/blob/master/docs/tuning.md)
- [mimalloc options](https://github.com/microsoft/mimalloc#environment-options)
