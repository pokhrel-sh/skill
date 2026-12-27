---
name: implement-load-shedding
description: Reject excess requests early and cheaply by priority so goodput stays flat past saturation, using concurrency limits, adaptive throttling or Envoy filters. Use when latency explodes and throughput collapses under a spike, when servers do work for clients that already timed out, or when autoscaling arrives too late. Not for per-customer quotas; see implement-distributed-rate-limiting.
license: MIT
metadata:
  subcategory: resilience
  technologies: envoy, http, grpc, any
  stage: implement
  level: senior
  environment: backend service
  tools: load testing tool, envoy
  outputs: admission control, priority scheme, overload test results
  related: implement-distributed-rate-limiting, implement-backpressure, prevent-cascading-failures, design-graceful-degradation, load-test-with-k6-or-locust
  version: '1.0'
  provenance: original
---

# Implement load shedding

End state: at twice the capacity, accepted requests keep normal latency, the surplus gets a refusal in a few milliseconds, and the least important work is refused first.

## Workflow

1. **Find the collapse point.** Load-test past saturation and plot goodput (successes within the client's timeout) against offered load. If goodput drops after the peak, shedding will help; if it plateaus, the queues are already bounded.
2. **Limit concurrency, not request rate.** Request costs vary and capacity shifts with cache state, while in-flight count tracks real occupancy. Start at peak healthy throughput x latency (500/s x 80 ms = 40 in flight), then adjust by test or use an adaptive limiter.
3. **Decide before spending.** Check admission ahead of authentication lookups, body parsing and database access. A refusal that costs a third of a request only moves the collapse to three times the load.
4. **Assign priority at the edge and propagate it.** Four levels suffice: critical user action, normal, retryable background, best effort. Shed from the bottom, each level having its own threshold (for example 70, 85, 95 and 100% of the limit).
5. **Discard stale work.** On dequeue, drop anything older than the client's timeout. Under overload, serving newest first yields more useful answers than FIFO, since the head of the queue has usually been abandoned.
6. **Answer clearly**: 503 for server overload or 429 for the caller's own excess, with a jittered `Retry-After`. In gRPC use `RESOURCE_EXHAUSTED` or `UNAVAILABLE`, bearing in mind that many clients automatically retry the latter.
7. **Throttle in the client as well.** Google's adaptive scheme rejects locally with probability

   ```text
   max(0, (requests - K * accepts) / (requests + 1))     K = 2, over the last 2 minutes
   ```

   so an overloaded server is not even burdened with refusing.

## Decisions

| Setting | Mechanism |
|---|---|
| Envoy in the path, stable latency baseline | `adaptive_concurrency` filter, which compares sampled latency with a measured minimum |
| Envoy, errors signal trouble | `admission_control` filter, based on success rate |
| Uneven request cost inside one app | In-process semaphore weighted by estimated cost |
| Known quota per customer | Rate limiting; separate concern, run both |

## Pitfalls

- **Shedding health checks.** Refused probes make the balancer remove the instance, pushing its load on to the others. Exempt them, on a reserved thread or port.
- **Fast failures attract traffic.** Least-request or latency-based balancing prefers the instance that rejects instantly. Exclude errors from the latency signal or use outlier detection.
- **Autoscaling blinded.** Shedding holds CPU below the scaling target, so new capacity never arrives. Scale on offered load, or set the shed threshold above the scale-out target.
- **Shedding mid-transaction.** Rejecting step 4 of 5 wastes the first four. Admit whole workflows with a session token, or give later steps higher priority.
- **Success metrics that omit refusals** make overload look healthy. Count sheds by priority as failures in the SLI.

## Verify

- Run 3x capacity for ten minutes: goodput stays within about 10% of peak and accepted p99 stays within the objective.
- Refusal cost, measured as CPU per rejected request, is a small percentage of a served one.
- During the test every critical-priority request succeeds while best effort is refused.
- Remove the load; full service returns inside a minute with no restart.

## References

- [AWS Builders' Library: Using load shedding to avoid overload](https://aws.amazon.com/builders-library/using-load-shedding-to-avoid-overload/)
- [Google SRE Book: Handling overload](https://sre.google/sre-book/handling-overload/)
- [Envoy adaptive concurrency filter](https://www.envoyproxy.io/docs/envoy/latest/configuration/http/http_filters/adaptive_concurrency_filter)
- [Envoy admission control filter](https://www.envoyproxy.io/docs/envoy/latest/configuration/http/http_filters/admission_control_filter)
