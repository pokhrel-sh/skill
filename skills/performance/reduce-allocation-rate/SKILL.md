---
name: reduce-allocation-rate
description: Cut the bytes and objects a program allocates per operation to lower garbage collection work, allocator time and latency jitter. Use when GC takes a noticeable share of CPU, when memory looks fine but collections run constantly, when malloc or mallocgc tops the profile, or when a hot path creates many temporary strings, boxes or slices. Not for memory that keeps growing; see profile-heap-growth.
license: MIT
metadata:
  subcategory: cpu
  technologies: go, java, cpp, javascript
  stage: optimize
  level: senior
  environment: any
  tools: pprof, java flight recorder, async-profiler
  outputs: allocation profile, reduced hot path, bytes per operation before and after
  related: profile-heap-growth, tune-jvm-garbage-collectors, reduce-dotnet-allocations-with-span, build-arena-and-pool-allocators, profile-cpu-with-flame-graphs
  version: '1.0'
  provenance: original
---

# Reduce allocation rate

Track bytes and objects allocated per operation. Heap size is a different quantity, and a program can churn gigabytes a second in a 100 MB heap.

## Baseline

Record, at fixed load: allocation rate, allocations per request, the GC's share of CPU, pause percentiles and throughput. Sources: `go test -bench . -benchmem`, `GODEBUG=gctrace=1`, `-Xlog:gc*`, or `--trace-gc` in Node.

If GC is under about 5% of CPU and pauses are within target, stop. This work makes code harder to read and will not pay.

## Workflow

1. **Profile allocations, not live memory.** The default view is often the wrong one:

   ```bash
   go tool pprof -sample_index=alloc_space "$URL/debug/pprof/allocs"
   asprof -e alloc -d 30 -f alloc.html "$PID"
   ```

   Flight Recorder's `jdk.ObjectAllocationSample` (JDK 16 and later) is cheap enough for production.
2. **Sort by bytes, then by count.** Bytes decide how often collection runs. Count matters for the allocator, and for tracing when objects survive.
3. **Work down this list, cheapest first**:
   1. Do not compute it: debug strings built when logging is off, repeated parsing, defensive copies.
   2. Size collections up front. Growing by doubling allocates about twice the final size in total.
   3. Stream instead of materialising: encode to the writer, iterate without intermediate lists.
   4. Avoid boxing: primitive collections, typed arrays, generics rather than `interface{}`.
   5. Reuse buffers per worker.
   6. Pool, as the last resort.
4. **In Go, ask the compiler**: `go build -gcflags='-m' ./... 2>&1 | grep escapes`. Common escapes are values passed to interfaces, closures that outlive the frame, and slices of unknown size.
5. **Lock the gain in** with an allocation assertion (`testing.AllocsPerRun`, or a `-benchmem` gate). Allocation counts are deterministic, which makes them reliable in CI.

## Decisions

- **Tune or reduce?** Doubling the heap headroom (`GOGC=200`, larger young generation) roughly halves collection frequency at the cost of memory, and takes a minute. Do it first if you have the RAM. In Go combine it with `GOMEMLIMIT` as protection against an OOM kill.
- **Pool** only objects that are large or costly to initialise and used briefly. Small short-lived objects are what generational collectors handle best, and pooling moves them to the old generation, where they cost more.

## Pitfalls

- **Pooled buffers that grew once stay large.** Drop any above a size cap before returning them.
- **Use after return to the pool** produces corruption that looks like a data race elsewhere. Copy anything that escapes.
- **`sync.Pool` of slices by value** allocates the slice header on every `Put`. Store pointers.
- **`substring` or sub-slices** of a large buffer keep the whole buffer alive: allocation falls, and retained memory rises.
- **Micro benchmarks with escape analysis** may show zero allocations for code that allocates once a real caller stores the result.

## Verify

- Bytes and allocations per operation, GC CPU share and p99, before and after at the same throughput.
- Peak resident memory did not grow; pools commonly trade one for the other.
- The race detector and a soak of an hour pass with pooling enabled.
- The production allocation profile no longer lists the target site in its top ten.

## References

- [Go: a guide to the garbage collector](https://go.dev/doc/gc-guide)
- [JEP 331: low-overhead heap profiling](https://openjdk.org/jeps/331)
- [async-profiler: profiling modes](https://github.com/async-profiler/async-profiler/blob/master/docs/ProfilingModes.md)
