---
name: prevent-goroutine-leaks
description: Find leaked goroutines in a Go service and restructure code so each goroutine has an owner and an exit. Use when runtime.NumGoroutine or memory climbs steadily, a pprof goroutine dump shows thousands stuck in "chan send" or "chan receive", or tests should fail on leaks. Not for designing cancellation itself; see design-go-context-cancellation.
license: MIT
metadata:
  subcategory: go
  technologies: go
  stage: debug
  level: mid
  environment: backend service
  tools: pprof, goleak, go test
  outputs: leak origin, ownership fix, leak test
  related: design-go-context-cancellation, profile-go-with-pprof-and-trace, diagnose-unexplained-memory-growth, build-go-http-services
  version: '1.0'
  provenance: original
---

# Prevent goroutine leaks

End state: the leaking `go` statement is identified by stack, its exit condition is explicit, and a test fails if it returns.

## Workflow

1. **Group stacks by count.** With `net/http/pprof` mounted:

   ```bash
   curl -s "$HOST/debug/pprof/goroutine?debug=1" | head -40
   curl -s "$HOST/debug/pprof/goroutine?debug=2" | grep -oE '\[[a-z ]+(, [0-9]+ minutes)?' | sort | uniq -c | sort -rn | head
   ```

   `debug=1` prints identical stacks once with a count; the largest growing group is the leak. `debug=2` adds how long each has been blocked, in minutes, and the `created by` line that names the culprit.
2. **Diff two snapshots under load** with `go tool pprof -base first.pb.gz second.pb.gz`. A big constant pool is not a leak.
3. **On Go 1.27+, ask the runtime.** `/debug/pprof/goroutineleak` reports goroutines blocked on a channel or lock that nothing runnable can reach (in 1.26 it needed `GOEXPERIMENT=goroutineleakprofile`). It has few false alarms, but misses leaks whose channel is still referenced from a global or a live struct, so an empty result does not clear you.
4. **Match the wait state to a cause.**

   | State | Typical cause |
   |---|---|
   | `chan send` | Receiver returned early after an error or timeout |
   | `chan receive` | Sender never closes; `for range ch` waits forever |
   | `select` | No `ctx.Done()` case, or a context nobody cancels |
   | `IO wait` in `persistConn.readLoop` paired with `writeLoop` | HTTP response body not closed: two goroutines per connection |
   | `semacquire` | `WaitGroup` with a missed `Done`, or a deadlock |

5. **Fix the ownership.** The function that starts a goroutine also waits for it. Prefer `errgroup.WithContext` with `SetLimit`, so that an error cancels the siblings and `Wait` collects them.

## Patterns that hold up

- **Result channel with room for every sender**: `make(chan result, n)`. If the caller gives up, senders still finish and the channel is garbage collected.
- **Every send in a pipeline is a `select`** with `ctx.Done()`. Guarding only the receive leaves the producer stuck.
- **Only the sender closes.** With several senders, one goroutine waits on the group and then closes.
- **Background loops expose `Close()`** that cancels and then blocks until the loop has exited.

## Pitfalls

- **Cancelling a context does not stop a goroutine blocked in a plain read or a cgo call.** Set a deadline on the connection or close it.
- **`time.After` in a loop** retained timers until they fired before Go 1.23. Main modules with an older `go` directive keep that behaviour on a newer toolchain, until Go 1.27 removed the compatibility setting.
- **`ticker.Stop()` does not close `ticker.C`**, so `for range ticker.C` hangs after a stop.
- **A drained but unclosed response body still leaks**, and closing without draining prevents connection reuse. Do both, with a size cap on the drain.
- **Libraries start goroutines too.** Database pools, gRPC connections and OpenTelemetry exporters need their `Close` or `Shutdown`.

## Verify

- Unit level: wrap the test in `testing/synctest` (Go 1.25+). It panics when the root function exits while goroutines in the bubble are still blocked. On older versions use `goleak.VerifyTestMain`.
- Service level: run fixed load for ten minutes, stop, wait past idle timeouts, and compare the goroutine count with the starting value.
- Exercise the failing branch, namely client disconnect, upstream timeout and first-error return, since the happy path rarely leaks.

## References

- [Go 1.27 release notes: goroutine leak profile](https://go.dev/doc/go1.27)
- [testing/synctest](https://pkg.go.dev/testing/synctest)
- [Go pipelines and cancellation](https://go.dev/blog/pipelines)
- [uber-go/goleak](https://github.com/uber-go/goleak)
