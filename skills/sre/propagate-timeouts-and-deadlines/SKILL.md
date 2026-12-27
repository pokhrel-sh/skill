---
name: propagate-timeouts-and-deadlines
description: Set timeouts on every remote call and carry one shrinking deadline across services so abandoned work stops. Use when requests hang for minutes, servers keep working after clients gave up, threads pile up on a slow database, an API returns 504 while the backend logs success, or idle connections produce sporadic 502s.
license: MIT
metadata:
  subcategory: resilience
  technologies: http, grpc, postgresql, any
  stage: implement
  level: senior
  environment: backend service
  tools: http client, tracing backend, fault injection proxy
  outputs: timeout inventory, deadline propagation, cancellation tests
  related: implement-retries-with-backoff-and-jitter, build-latency-budget-for-request, design-grpc-services-and-deadlines, design-go-context-cancellation, prevent-cascading-failures
  version: '1.0'
  provenance: original
---

# Propagate timeouts and deadlines

End state: every blocking call has a limit, limits shrink as the request goes deeper, and when the user is gone the work stops, down to the database query.

## Discover

Inventory the effective limits. Several common clients wait indefinitely unless told otherwise: Go's zero-value `http.Client`, Python `requests`, Java's `HttpClient` requests, and gRPC calls, which have no default deadline. Also list the proxies' values: nginx `proxy_read_timeout` is 60 s and Envoy's route timeout is 15 s when unset.

## Workflow

1. **Start from the user.** Choose the longest wait that still has value, such as 3 s for a page or 10 s for a payment, and set the deadline once at the edge.
2. **Convert to an absolute deadline on arrival, and send remaining time on the wire.** Relative durations avoid depending on synchronised clocks. gRPC does this with `grpc-timeout`; for HTTP choose a header, and have middleware set the request context from it, subtracting time already spent queueing.
3. **Give each hop the lesser of its own limit and the time left**, minus a reserve of 50 to 100 ms to build an error response.

   ```python
   import time

   class DeadlineExceeded(Exception):
       pass

   def call_budget(deadline, own_limit, reserve=0.05):
       """Seconds this call may take; raises when too little time is left."""
       left = deadline - time.monotonic() - reserve
       if left <= 0:
           raise DeadlineExceeded()
       return min(left, own_limit)
   ```

4. **Set connect and total limits separately.** Connecting inside a region should take milliseconds; 250 ms to 1 s detects a dead host quickly, whereas one 30 s total hides it.
5. **Derive each limit from that dependency's p99.9**, accepting an explicit false-timeout rate, and re-check it quarterly.
6. **Cancel for real.** Pass the context, abort signal or cancellation token into every client. In PostgreSQL use `SET LOCAL statement_timeout` within the transaction, because closing the client connection does not by itself stop a running query (PostgreSQL 14 added `client_connection_check_interval` for that, off by default).
7. **Check for expiry before expensive steps and when dequeuing.** Work whose caller has left should be discarded.

## Pitfalls

- **Read timeouts are not total timeouts.** `requests.get(url, timeout=5)` allows 5 s between bytes, so a dribbling server can hold you for hours. Enforce an overall deadline outside.
- **Outer shorter than inner.** When the gateway gives up at 30 s and the service at 60 s, the client retries while the first attempt still runs, doubling load exactly when things are slow.
- **Keep-alive races.** If the backend closes idle connections sooner than the load balancer does, the balancer occasionally sends on a dying socket and returns 502. Backend idle timeout must exceed the balancer's (60 s on an AWS ALB by default).
- **Pool wait is not covered.** Time spent waiting to borrow a connection often has its own setting, frequently 30 s or unlimited, and dominates during saturation.
- **Cancelling non-idempotent writes** leaves an unknown outcome. Detach the commit from the request context, or make it queryable by key.
- **Detached work inheriting the deadline.** An audit write launched at the end of a request dies when the request does. Give it a fresh limit with the trace context copied across.

## Verify

- Blackhole a dependency (drop packets, not refuse) and measure: callers return at their limit, and thread and connection counts return to baseline.
- Disconnect the client mid-request; within a second or two the deepest span ends as cancelled and `pg_stat_activity` shows no orphan query.
- In a trace of a timed-out request no child span outlives the root by more than the reserve.
- Static check: fail the build on client construction without a timeout.

## References

- [gRPC deadlines](https://grpc.io/docs/guides/deadlines/)
- [AWS Builders' Library: Timeouts, retries and backoff with jitter](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/)
- [Google SRE Book: Addressing cascading failures](https://sre.google/sre-book/addressing-cascading-failures/)
