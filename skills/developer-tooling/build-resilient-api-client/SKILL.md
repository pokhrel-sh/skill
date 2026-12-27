---
name: build-resilient-api-client
description: Wrap a third-party or internal HTTP API in a client with deadlines, safe retries, token refresh, rate-limit handling and typed errors. Use when an integration hangs forever, a provider blip takes your service down, retries create duplicate orders, or logs only say "ECONNRESET" or "Unexpected token <". Not for tuning the backoff algorithm; see implement-retries-with-backoff-and-jitter.
license: MIT
metadata:
  subcategory: sdk
  technologies: http, python, node.js, go
  stage: implement
  level: mid
  environment: backend service
  tools: http client library, fault-injecting mock server
  outputs: client module, retry policy table, failure-injection tests
  related: implement-retries-with-backoff-and-jitter, propagate-timeouts-and-deadlines, implement-idempotency-keys, tune-http-client-connection-pools, design-multi-language-sdks
  version: '1.0'
  provenance: original
---

# Build a resilient API client

End state: one module owns every call to the provider, each call finishes or fails within a known time, and the caller gets an error it can act on.

## Discover

- The library's real timeout defaults. Python `requests` has none and waits forever. `httpx` uses 5 s per phase. Node's built-in `fetch` waits up to 300 s for headers and again between body chunks. Go's `http.DefaultClient` has none.
- Retries that already exist. An SDK, a mesh sidecar and your own loop at three attempts each turn one request into 27.
- The provider's contract on idempotency keys, `Retry-After`, rate-limit headers and token lifetime.

## Workflow

1. **Set a total deadline and a per-attempt timeout.** The total covers all attempts, sleeps and token refreshes. A library "timeout" is often per socket read, so a server dripping one byte a second never trips it.
2. **Classify every outcome** in one function that returns retry, fail or refresh. The table below is the starting point.
3. **Obey `Retry-After`** in both forms, seconds and HTTP date. If it exceeds the remaining deadline, fail immediately and carry the value in the error so a job queue can reschedule.
4. **Make writes retryable on purpose.** Create the idempotency key once per logical operation, outside the retry loop, and store it with the business record so a process restart reuses it.
5. **Refresh tokens with a single flight.** On 401, one caller refreshes and the others wait; replay the request once only. A second 401 is a permissions fault.
6. **Cap concurrency per provider**, so its slowness fills one small pool and not every worker you have.
7. **Return typed errors** carrying category, status, provider request ID, attempt count and elapsed time. Redact authorization headers and bodies before logging.

## Decisions

| Outcome | GET, PUT, DELETE | POST without key | POST with key |
|---|---|---|---|
| Connection refused, DNS failure | Retry | Retry, nothing was sent | Retry |
| Reset or timeout after sending | Retry | Do not retry; reconcile by lookup | Retry with the same key |
| 429, or 503 with `Retry-After` | Retry after the delay | Retry after the delay if the provider says it rejected the request | Retry after the delay |
| 500, 502, 504 | Retry | Do not retry | Retry |
| 400, 403, 404, 422 | Fail | Fail | Fail |
| 409 on an idempotency key | n/a | n/a | Read the provider docs: often "still in progress", so wait |

## Pitfalls

- **Occasional `ECONNRESET` on an idle service** is usually a pooled connection the peer closed first. Keep your idle timeout below the server's or load balancer's, and do not count it as a provider outage.
- **"Unexpected token <"** means a proxy or login page returned HTML, sometimes with status 200. Check `Content-Type` before parsing and keep the first few hundred bytes in the error.
- **Not consuming the body** of a failed response leaks the connection in Go and Node, and the pool runs dry minutes later.
- **`urllib3.Retry(total=3)` ignores 5xx** unless `status_forcelist` is set, and skips POST by default. Many "retrying" sessions retry only connection errors.
- **A circuit breaker shared across endpoints or tenants** lets one bad path block healthy ones. Key it by the unit that fails together.

## Verify

Run the client against a local server that can misbehave on command:

- Accept the connection and send nothing; send headers and then one byte per second. Both must end at the total deadline.
- Commit the POST, then drop the connection before replying. Exactly one record exists after the retry.
- Return 429 with `Retry-After` as a date. The next attempt arrives after it.
- Expire the token under 50 concurrent calls. The token endpoint sees one request.
- Take the provider down for a minute while sending unrelated traffic. Unrelated latency stays flat.

## References

- [RFC 9110, Retry-After](https://www.rfc-editor.org/rfc/rfc9110#field.retry-after)
- [Requests: timeouts](https://requests.readthedocs.io/en/latest/user/advanced/#timeouts)
- [urllib3 Retry](https://urllib3.readthedocs.io/en/stable/reference/urllib3.util.html#urllib3.util.Retry)
