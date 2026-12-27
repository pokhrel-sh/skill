---
name: design-error-handling-strategy
description: Define one error taxonomy for a codebase covering what to retry, translate, surface or crash on, with context preserved and each failure logged once. Use when catch blocks swallow exceptions, the same failure appears five times in logs, users see "Something went wrong" for fixable input, or retries hammer a permanent failure. Not for HTTP error body formats; see design-api-error-contracts.
license: MIT
metadata:
  subcategory: design
  technologies: any
  stage: design
  level: senior
  environment: any
  tools: linter, log search
  outputs: error taxonomy, boundary handlers, lint rules, fault-injection tests
  related: design-api-error-contracts, implement-retries-with-backoff-and-jitter, design-go-errors-and-wrapping, design-rust-error-types, design-structured-logging
  version: '1.0'
  provenance: original
---

# Design an error handling strategy

End state: given any failure, the code decides by category, the original cause survives to one log entry, and no layer guesses from message text.

## Discover

```bash
# swallowed or over-broad handlers
rg -n -U 'catch\s*(\([^)]*\))?\s*\{\s*\}' -g '*.{ts,js,java,cs,kt}'
rg -n -A2 'except( Exception)?:' -g '*.py'
rg -n '\b_ :?= .*\(' -g '*.go'
```

Then take one recent incident and count the log lines produced by its root failure. More than one means layers log and rethrow.

## Workflow

1. **Adopt categories defined by the caller's next action**, not by the source:

   | Category | Example | Action |
   |---|---|---|
   | Rejected input | Invalid date, insufficient funds | Return to caller as a value; no stack trace, no alert |
   | Conflict | Version mismatch, unique violation | Reread, then decide; may retry the whole operation |
   | Transient | Timeout, 503, deadlock | Retry with a budget if idempotent |
   | Unavailable | Dependency down beyond the budget | Degrade or fail fast; alert on rate |
   | Defect | Null dereference, broken invariant | Do not handle locally; let the boundary log and fail the unit of work |

2. **Translate at each boundary.** The repository turns SQLSTATE `23505` into `EmailTaken`. Domain code must never import driver exceptions. Unrecognised ones pass through unchanged instead of becoming a vague `DataError`.
3. **Handle in only two places**: where recovery is possible, and at the outermost boundary (request handler, job runner, `main`). Layers between add context and propagate.
4. **Preserve the cause**: `raise X(...) from err`, `new Error(msg, { cause: err })`, `fmt.Errorf("load user %s: %w", id, err)`.
5. **Attach stable codes and structured fields.** Callers branch on `code`; messages are for humans and may change.
6. **Define partial failure for batches.** Return per-item results; one exception for 500 items forces the caller to redo 499.
7. **Lint the rule** (`no-empty`, `@typescript-eslint/no-floating-promises`, Ruff `BLE001` and `B904`, `errcheck`) so it survives new contributors.

## Decisions

- Expected in normal use and the immediate caller must react: result type or typed return.
- Rare, handled far up: exception or propagated error.
- Process state may be corrupt: terminate and let the supervisor restart. Continuing risks writing bad data.
- Timeout on a write: outcome is unknown, not failed. Query status or retry with the same idempotency key.

## Pitfalls

- **`fetch` resolves on 404 and 500.** Only network failure rejects; without checking `response.ok` the error surfaces later as a JSON parse failure.
- **`Promise.all` rejects on the first failure while the others keep running**, so side effects continue after you reported failure. Use `allSettled` when you need every outcome.
- **Catching cancellation.** Broad handlers that eat Kotlin `CancellationException` or Java `InterruptedException` make shutdown hang. Rethrow, or restore the interrupt flag.
- **Cleanup hides the cause.** An exception thrown in `finally` replaces the original.
- **Retries at three layers** multiply: 3 x 3 x 3 is 27 calls to a struggling dependency. Assign retries to one layer.
- **Secrets in messages.** Driver errors may contain connection strings and row values; map them before returning to clients.

## Verify

- Inject each category at the lowest layer. Assert the user-visible result, the retry count and exactly one log event with the root cause attached.
- Kill the database mid-request: status, alert and recovery behave as the table says.
- Rejected input produces no error-level log.

## References

- [PostgreSQL error codes](https://www.postgresql.org/docs/current/errcodes-appendix.html)
- [MDN: Error cause](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Error/cause)
- [Go: working with errors](https://go.dev/blog/go1.13-errors)
