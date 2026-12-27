---
name: implement-retries-with-backoff-and-jitter
description: Implement retries that recover from transient faults without multiplying load, using error classification, full jitter, retry budgets and a single retrying layer. Use when a brief blip turns into a retry storm, traffic triples during an outage, retries create duplicate orders, or when choosing backoff and attempt limits for an HTTP, gRPC or AWS client.
license: MIT
metadata:
  subcategory: resilience
  technologies: http, grpc, aws sdk, envoy
  stage: implement
  level: mid
  environment: backend service
  tools: http client, fault injection proxy
  outputs: retry policy, retry budget, attempt metrics
  related: propagate-timeouts-and-deadlines, implement-idempotency-keys, implement-circuit-breakers, prevent-cascading-failures, handle-dead-letter-queues-and-replay
  version: '1.0'
  provenance: original
---

# Implement retries with backoff and jitter

End state: isolated failures are invisible to users, and in a full outage total attempts stay within about 10-20% above normal traffic.

## Workflow

1. **Pick the one layer that retries.** Attempts multiply: three layers with 3 attempts each send 27 requests to the bottom. Prefer the layer directly above the failure for connection errors, or the outermost for whole-operation retries, and disable the others. Check SDK defaults, service mesh policies and load balancers, since many retry already.
2. **Classify before retrying**

   | Outcome | Retry? |
   |---|---|
   | Connection refused, DNS failure, reset before sending | Yes, any method |
   | 502, 503, 504, timeout after sending | Only if idempotent or keyed; the work may have happened |
   | 429, or 503 with `Retry-After` | Yes, no sooner than told |
   | 500 | Rarely helps; one attempt at most unless documented as transient |
   | 400, 401, 403, 404, 409, 422 | No (401 once, after refreshing the token) |

3. **Use full jitter**: sleep a uniform random time between zero and the capped exponential.

   ```python
   import random

   def backoff(attempt, base=0.05, cap=20.0):
       """Seconds to wait before retry number `attempt`, starting at 0."""
       return random.uniform(0, min(cap, base * 2 ** attempt))
   ```

   A longer base (about 1 s) suits throttling, a short one (about 50 ms) transient faults.
4. **Add a retry budget.** Backoff alone only delays a storm: under steady new traffic each request still brings its extra attempts. Keep a token bucket per client; every retry spends tokens and every success returns a little. Existing versions: Envoy `retry_budget` (20% of active requests by default), gRPC `retryThrottling` (`maxTokens`, `tokenRatio`), and the AWS SDK standard mode quota of 500 tokens.
5. **Bound by the caller's deadline.** Before sleeping, check that remaining time exceeds the delay plus a realistic attempt. Otherwise fail now.
6. **Send the attempt number** in a header or span attribute so servers can shed retries first and dashboards can separate them.
7. **For background work, requeue with delay** instead of sleeping in a worker, and send to a dead-letter queue after the limit.

## Pitfalls

- **Exponential without jitter** synchronises clients into waves that hit exactly when the server recovers.
- **Timeout shorter than server processing time.** Every attempt is abandoned while the server completes it, so load rises and success never comes. Compare the timeout with the server-side p99.9 first.
- **AWS SDK behaviour changed in 2026.** The new standard mode, opted into with `AWS_NEW_RETRIES_2026=true` until it becomes default, uses a 50 ms base for transient errors, 1 s for throttling, and charges 14 tokens per transient retry against 5 per throttled one. `max_attempts=3` includes the first request.
- **gRPC treats `maxAttempts` above 5 as 5** unless the client raises its own cap, and the policy retries only the status codes you list.
- **Retrying the same bad host.** Choose another endpoint for the second attempt; in Envoy use the `previous_hosts` retry host predicate.
- **Success-rate metrics counted after retries** hide a dependency failing half its calls. Record first-attempt success separately.
- **Streaming bodies** cannot be replayed once consumed; buffer them or do not retry.

## Verify

- Return 503 for 100% of calls at normal load. Attempts per second at the dependency must plateau near your budget, not at N times traffic.
- Fail 1% at random: user-visible errors fall to roughly 0.01% with one retry.
- Drop the response after the server commits; exactly one side effect exists.
- Plot retry times from 1,000 clients after a common failure. The spread is flat, with no spikes.

## References

- [AWS Builders' Library: Timeouts, retries and backoff with jitter](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/)
- [AWS SDK retry behavior](https://docs.aws.amazon.com/sdkref/latest/guide/feature-retry-behavior.html)
- [gRPC retry design (gRFC A6)](https://github.com/grpc/proposal/blob/master/A6-client-retries.md)
- [Google SRE Book: Handling overload](https://sre.google/sre-book/handling-overload/)
