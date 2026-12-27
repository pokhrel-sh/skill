---
name: profile-go-with-pprof-and-trace
description: Pick and read the right Go profile for a CPU, memory, lock or latency problem. Use when a Go service is slow or allocates heavily, a CPU profile looks nearly empty while requests are slow, mutex or block profiles come back empty, or you need to explain a p99 spike with the execution tracer. Not for goroutine counts that only grow; see prevent-goroutine-leaks.
license: MIT
metadata:
  subcategory: go
  technologies: go
  stage: optimize
  level: mid
  environment: backend service
  tools: go tool pprof, go tool trace, benchstat
  outputs: before and after profiles, identified hot path, benchmark comparison
  related: prevent-goroutine-leaks, profile-cpu-with-flame-graphs, profile-off-cpu-waits, reduce-allocation-rate, analyze-tail-latency
  version: '1.0'
  provenance: original
---

# Profile Go with pprof and trace

End state: the bottleneck is shown by the profile type suited to it, and a comparison profile proves the change moved it.

## Choose the profile

| Question | Collect | Read as |
|---|---|---|
| Where is CPU burnt? | `/debug/pprof/profile?seconds=30` | Flame graph, flat then cumulative |
| What creates garbage? | `/debug/pprof/allocs` | `-sample_index=alloc_space` |
| What is retained? | `/debug/pprof/heap?gc=1` | `-sample_index=inuse_space` |
| Lock contention? | `/debug/pprof/mutex` | Attributed to the goroutine that *held* the lock |
| Waiting on channels or locks? | `/debug/pprof/block` | Attributed to the waiter |
| One slow request, scheduling, GC assists? | `/debug/pprof/trace?seconds=5` | `go tool trace` |

First compute utilisation from the CPU profile header: "Total samples = 3s" over "Duration: 30s" is 0.1 core. The program is waiting, so go to `block` or the tracer; do not optimise functions that show up in it.

## Workflow

1. **Turn on what is off by default.** Mutex and block profiles are empty until you call `runtime.SetMutexProfileFraction(100)` and `runtime.SetBlockProfileRate(10_000)`. The second argument is nanoseconds of blocking per sample; `1` records everything and is expensive.
2. **Capture under representative load** and store the binary's version with the file.
3. **Compare, do not eyeball.**

   ```bash
   go tool pprof -http=localhost:0 -diff_base before.pb.gz after.pb.gz
   go test -run '^$' -bench BenchmarkEncode -benchmem -count=10 . > new.txt
   benchstat old.txt new.txt
   ```

4. **For intermittent spikes, keep a flight recorder.** `trace.NewFlightRecorder` (`runtime/trace`, Go 1.25+) holds the last seconds in memory. Call `WriteTo` when a request exceeds its threshold, and you get the trace *leading up to* the problem.
5. **Label work** with `pprof.Do(ctx, pprof.Labels("route", route), fn)`, then filter by `-tagfocus`. This splits a shared encoder's cost by endpoint.
6. **Explain an allocation** with `go build -gcflags=-m ./pkg 2>&1 | grep 'escapes to heap'` for the package named by the profile only.

## Pitfalls

- **Heap profiles describe the last completed GC**, not this instant, and sample one allocation per 512 KiB on average. Small counts are noise.
- **RSS above `inuse_space` is normal**: `GOGC=100` lets the heap roughly double, and stacks, fragmentation and cgo memory are absent from the profile. Check `/memory/classes/` in `runtime/metrics` before suspecting a leak.
- **`runtime.gcAssistAlloc` or `mallocgc` near the top** points at the allocation profile, not at tuning GC. Set `GOMEMLIMIT` below the container limit when the heap is large.
- **Before Go 1.25, `GOMAXPROCS` ignored CPU limits.** A 2-CPU container on a 64-core node shows throttling and idle Ps in the trace. Upgrade, or set it explicitly.
- **"profile duration exceeds server's WriteTimeout"**: serve pprof from a separate `http.Server`, bound to localhost. The blank import registers handlers on `DefaultServeMux`, which may be public.
- **Microbenchmarks deleted by the compiler** report a fraction of a nanosecond. Use `for b.Loop()` (Go 1.24+), which keeps results alive.

## Verify

- `benchstat` shows a change with p below 0.05 over at least ten runs. A `~` means no demonstrated difference.
- A production profile after rollout shows the target frame reduced, and latency at the same request rate moved in the same direction.
- Feed a merged CPU profile back as `default.pgo` in the main package only after code changes settle, and measure that separately.

## References

- [Go diagnostics guide](https://go.dev/doc/diagnostics)
- [runtime/pprof](https://pkg.go.dev/runtime/pprof)
- [Flight recorder in Go 1.25](https://go.dev/blog/flight-recorder)
- [A guide to the Go garbage collector](https://go.dev/doc/gc-guide)
