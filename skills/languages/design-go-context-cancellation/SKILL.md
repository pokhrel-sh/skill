---
name: design-go-context-cancellation
description: Thread context through Go code so deadlines, client disconnects and shutdown stop work promptly and report why. Use when logs show unexplained "context canceled", background work dies when the handler returns, timeouts do not stop a query or subprocess, or go vet reports lostcancel. Not for hunting leaked goroutines; see prevent-goroutine-leaks.
license: MIT
metadata:
  subcategory: go
  technologies: go
  stage: design
  level: mid
  environment: backend service
  tools: go vet
  outputs: cancellation policy, reworked signatures, cancellation tests
  related: prevent-goroutine-leaks, propagate-timeouts-and-deadlines, coordinate-graceful-shutdown, design-go-errors-and-wrapping, build-go-http-services
  version: '1.0'
  provenance: original
---

# Design Go context cancellation

End state: each operation runs under a context whose lifetime matches the work, and logs distinguish "client left", "we timed out" and "shutting down".

## Workflow

1. **Trace the root of each context.** An HTTP request context ends when the client disconnects *or* `ServeHTTP` returns. Anything meant to survive the response needs another root:

   ```go
   bg, cancel := context.WithTimeout(context.WithoutCancel(r.Context()), 30*time.Second)
   ```

   `WithoutCancel` (Go 1.21) keeps trace and log values, but removes the deadline too, so always add a new one. The job also needs tracking for shutdown.
2. **Set deadlines at entry points and shrink inward.** A child can only shorten the parent's deadline. Before an expensive step, check `time.Until(deadline)` and fail early if the remaining time cannot cover it.
3. **Attach reasons.** Create with `context.WithCancelCause` or `WithTimeoutCause` and log `context.Cause(ctx)`; `ctx.Err()` stays `context.Canceled` or `DeadlineExceeded` for matching. From Go 1.26 `signal.NotifyContext` records which signal arrived.
4. **Bridge APIs that ignore context.** `context.AfterFunc(ctx, func() { conn.SetReadDeadline(time.Now()) })` unblocks a read on cancellation. Call the returned `stop` when finished, and clear the deadline before reusing the connection.
5. **Map outcomes at the edge.** Client gone: no error metric, no page. Own deadline: 504. Check `r.Context().Err()` to tell them apart, not the wrapped error text.

## Rules for signatures

- First parameter, never a struct field, except where the struct *is* one request.
- Values are for request-scoped metadata read by middleware. If a function fails without the value, it should be an argument.
- A `context.Background()` deep inside a call chain is a severed link. Grep for it outside `main`, tests and job runners.

## Pitfalls

- **Cancelling too early.** `defer cancel()` in a helper that returns `*http.Response` kills the body: the caller's read fails with "context canceled" although the request succeeded. Return the cancel function or read the body first.
- **`WithTimeoutCause` reports its cause only when the timer fires.** A normal `cancel()` leaves `Cause` as plain `context.Canceled`.
- **`exec.CommandContext` kills only the direct child.** Grandchildren that hold the output pipe keep `Wait` blocked. Set `cmd.WaitDelay`, and override `cmd.Cancel` to signal the process group (Go 1.20+).
- **`http.Server.WriteTimeout` does not cancel the request context.** The handler runs on and its writes fail. Use `http.TimeoutHandler` or an explicit deadline.
- **A disconnect may go unnoticed** on HTTP/1.1 while the request body is unread, since the server starts its background read only after the body is consumed.
- **`BeginTx(ctx)` ties the entire transaction to that context.** Cancelling it rolls back, and a later `Commit` returns an error.
- **`select` picks randomly when several cases are ready.** A loop with work available can continue after cancellation; check `ctx.Err()` at the top.
- **`http.Client.Timeout` includes reading the body**, so it breaks long downloads even when bytes are flowing.

## Verify

- Cancel midway in a test for each external call and assert return within a bound such as 100 ms, with `errors.Is(err, context.Canceled)`.
- `go vet ./...` shows no `lostcancel`.
- `curl --max-time 1` against a slow endpoint: the log records a client cancellation and the database shows no running query afterwards.

## References

- [context package](https://pkg.go.dev/context)
- [net/http Request.Context](https://pkg.go.dev/net/http#Request.Context)
- [Contexts and structs](https://go.dev/blog/context-and-structs)
- [os/exec Cmd.WaitDelay](https://pkg.go.dev/os/exec#Cmd)
