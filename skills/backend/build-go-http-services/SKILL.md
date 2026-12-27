---
name: build-go-http-services
description: Build Go HTTP services on net/http with server and client timeouts, method routing, body limits, clean shutdown and bounded database pools. Use when connections pile up until "too many open files", when requests hang on a slow upstream, when streaming is cut after WriteTimeout, when pprof is exposed publicly, or when starting a Go API. Not for leak hunting; see prevent-goroutine-leaks.
license: MIT
metadata:
  subcategory: frameworks
  technologies: go
  stage: implement
  level: mid
  environment: backend service
  tools: go toolchain, curl
  outputs: server skeleton, middleware chain, client configuration, handler tests
  related: prevent-goroutine-leaks, design-go-context-cancellation, profile-go-with-pprof-and-trace, design-go-errors-and-wrapping, coordinate-graceful-shutdown
  version: '1.0'
  provenance: original
---

# Build Go HTTP services

End state: a slow client, a slow upstream or a deploy each hits a limit you chose, and handlers can be tested without a network.

## Workflow

1. **Never use `http.ListenAndServe` directly.** Its server has no timeouts, so idle or slow clients hold goroutines and file descriptors forever.

   ```go
   func run(handler http.Handler) error {
   	ctx, stop := signal.NotifyContext(context.Background(), syscall.SIGINT, syscall.SIGTERM)
   	defer stop()
   	srv := &http.Server{
   		Addr:              ":8080",
   		Handler:           handler,
   		ReadHeaderTimeout: 5 * time.Second,
   		ReadTimeout:       15 * time.Second,
   		WriteTimeout:      30 * time.Second,
   		IdleTimeout:       90 * time.Second,
   	}
   	errc := make(chan error, 1)
   	go func() { errc <- srv.ListenAndServe() }()
   	select {
   	case err := <-errc:
   		return err
   	case <-ctx.Done():
   		stop() // a second signal now kills the process
   	}
   	sctx, cancel := context.WithTimeout(context.Background(), 20*time.Second)
   	defer cancel()
   	return errors.Join(srv.Shutdown(sctx), closePools())
   }
   ```

   `ListenAndServe` returns as soon as `Shutdown` *begins*. If `main` returns at that point, in-flight requests die.
2. **Route with the standard mux** (Go 1.22+): `mux.HandleFunc("GET /orders/{id}", h)` and `r.PathValue("id")`. A wrong method yields 405 by itself.
3. **Give handlers their dependencies** through a struct or a closure, and return `http.Handler` from a constructor so that tests can build it.
4. **Bound input**: `r.Body = http.MaxBytesReader(w, r.Body, 1<<20)`, then map `*http.MaxBytesError` to 413.
5. **Configure one shared client per upstream.** `http.DefaultClient` has no timeout, and the transport keeps only two idle connections per host. Under load it therefore opens and closes sockets constantly. Raise `MaxIdleConnsPerHost`, set `Timeout`, and always drain and close response bodies.
6. **Limit the database pool.** `sql.DB` allows unlimited open and two idle connections. Set `SetMaxOpenConns`, `SetMaxIdleConns` and `SetConnMaxLifetime`.
7. **Serve pprof on a private listener.** Importing `net/http/pprof` registers it on `DefaultServeMux`, which becomes public if you pass a `nil` handler.

## Decisions

- **Router library or not?** The standard mux covers methods, wildcards and precedence. Add a library for route groups or regular expressions, not from habit.
- **`TimeoutHandler` or context deadlines?** `http.TimeoutHandler` buffers the response and does not support flushing. Prefer deadlines on `r.Context()` that reach the database and upstream calls.

## Pitfalls

- **`WriteTimeout` ends server-sent events and big downloads** midway without an error on the server. Extend it per request with `http.NewResponseController(w).SetWriteDeadline(...)`.
- **Pattern `/` matches everything.** Use `GET /{$}` for the root only; otherwise typos return the home page with 200.
- **`r.Context()` is cancelled when the handler returns**, which stops goroutines you started. Use `context.WithoutCancel` with a new timeout, and track them for shutdown.
- **Writing after `http.Error` without `return`** produces "superfluous response.WriteHeader call" and a mixed body.
- **`Shutdown` ignores hijacked connections** such as WebSockets.
- **CPU limits before Go 1.25:** `GOMAXPROCS` equals the node's cores, not the container's quota, which causes throttling. Newer toolchains read the cgroup limit. Set `GOMEMLIMIT` in any version.
- **`ReverseProxy.Director` is deprecated in 1.26.** Clients can strip the headers it adds; use `Rewrite`.
- **Cookie-authenticated endpoints** need cross-site protection; `http.CrossOriginProtection` (1.25+) provides it without tokens.

## Verify

- Open a raw connection, send half a header and wait: it closes after `ReadHeaderTimeout`.
- Start a slow request, send SIGTERM, and see it finish with 200 while new connections are refused.
- Post a body one byte over the limit and expect 413.
- Run `go test -race ./...` with `httptest`, and compare `runtime.NumGoroutine()` before and after a load run.
- Request `/debug/pprof/` on the public port and expect 404.

## References

- [net/http Server and timeouts](https://pkg.go.dev/net/http#Server)
- [Routing enhancements for Go 1.22](https://go.dev/blog/routing-enhancements)
- [Managing database connections](https://go.dev/doc/database/manage-connections)
- [Go 1.25 release notes: container-aware GOMAXPROCS](https://go.dev/doc/go1.25#container-aware-gomaxprocs)
