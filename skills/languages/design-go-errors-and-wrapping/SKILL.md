---
name: design-go-errors-and-wrapping
description: Decide what a Go package's errors expose, when to wrap with %w, and where to log them. Use when errors.Is unexpectedly returns false, a nil error compares as non-nil, the same failure is logged at five levels, callers match on err.Error() strings, or a dependency's error type leaked into your API. Not for language-neutral error policy; see design-error-handling-strategy.
license: MIT
metadata:
  subcategory: go
  technologies: go
  stage: design
  level: mid
  environment: any
  tools: go vet, errorlint
  outputs: error contract per package, wrapping rules, error tests
  related: design-error-handling-strategy, design-rust-error-types, design-go-context-cancellation, design-api-error-contracts
  version: '1.0'
  provenance: original
---

# Design Go errors and wrapping

End state: each package documents the errors callers may test for, everything else is opaque, and one place per request logs the full message.

## Workflow

1. **Write the contract before the errors.** For each exported function list conditions a caller handles in code. Only those become exported.

   | Caller needs | Provide |
   |---|---|
   | A yes/no condition | Sentinel: `var ErrNotFound = errors.New("store: not found")` |
   | Data such as field or retry delay | Struct type with a pointer-receiver `Error` method |
   | Behaviour across packages | Small interface, for example `Temporary() bool` |
   | Nothing | `fmt.Errorf` with `%v` |

2. **Treat `%w` as an API promise.** Wrapping `sql.ErrNoRows` with `%w` makes your storage engine part of the contract: someone will test for it. Translate at the boundary into `ErrNotFound`, and use `%v` for the detail.
3. **Add what the caller does not know.** `open config "x.yml": permission denied` reads well; `failed to load: error opening: could not read:` repeats verbs. The callee already names its own arguments (`os.PathError` includes the path), so do not add them twice.
4. **Handle once.** Either return the error or log it. Middleware logs with request identifiers and maps the type to a status.
5. **Combine properly.** `errors.Join(err, f.Close())` keeps both testable. For writes, capture the close error through a named result:

   ```go
   defer func() { err = errors.Join(err, f.Close()) }()
   ```

6. **Extract with types.** The generic `errors.AsType` (Go 1.26) takes the wanted type as its type argument and returns the value and a bool, avoiding the target-pointer mistakes of `errors.As`.

## Pitfalls

- **Typed nil.** A function that declares `var e *MyErr` and returns it as `error` gives a non-nil interface. Return the literal `nil`, and declare helper results as `error`, never as `*MyErr`.
- **Value and pointer types do not match each other.** If `Error()` has a value receiver, both `MyErr{}` and `&MyErr{}` satisfy `error`, but `errors.As` with one target misses the other. Use pointer receivers so only one compiles.
- **`==` on a wrapped sentinel is false.** The exception is `io.EOF`: `io.Reader` implementations must return it bare, because the standard library compares directly. Do not wrap it inside `Read`.
- **`:=` in an inner scope shadows `err`**, and the outer one is returned as nil. This is most common around transactions with a deferred rollback.
- **`errors.Join(nil, nil)` returns nil**, but the joined message is multi-line and breaks line-based log parsing. Emit it as a structured field.
- **A comparable struct error matches by value** under `errors.Is`, so two different "not found" errors with the same fields are equal. Implement `Is(target error) bool` when matching should look only at the code.
- **Panicking across a package boundary** for ordinary failures forces every caller to recover. Limit panics to programmer errors, and recover once per goroutine; an HTTP server's recovery does not cover goroutines started by the handler.

## Verify

- For each documented error, a test calls the real failing path and uses `errors.Is` or `AsType` through every wrapping layer.
- A test asserts that the internal driver error is *not* reachable: `errors.Is(err, sql.ErrNoRows)` is false.
- `golangci-lint run --enable-only errorlint,errcheck,nilerr` is clean.
- Trigger one failure in a running service and count log lines carrying its request ID at error level: exactly one.

## References

- [Working with errors in Go 1.13](https://go.dev/blog/go1.13-errors)
- [errors package](https://pkg.go.dev/errors)
- [Go FAQ: why is my nil error value not equal to nil](https://go.dev/doc/faq#nil_error)
