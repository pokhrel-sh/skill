---
name: implement-circuit-breakers
description: Add circuit breakers with sensible failure classification, windows, half-open probing and scope, using resilience4j, Polly, Envoy or similar. Use when a slow dependency ties up all threads, when a breaker never opens or opens for the whole fleet on one bad shard, or when CallNotPermittedException or BrokenCircuitException floods the logs. Not for concurrency caps; see isolate-failures-with-bulkheads.
license: MIT
metadata:
  subcategory: resilience
  technologies: resilience4j, polly, envoy, any
  stage: implement
  level: senior
  environment: backend service
  tools: resilience library, fault injection proxy
  outputs: breaker configuration, fallback behaviour, state metrics
  related: isolate-failures-with-bulkheads, implement-retries-with-backoff-and-jitter, propagate-timeouts-and-deadlines, design-graceful-degradation, prevent-cascading-failures
  version: '1.0'
  provenance: original
---

# Implement circuit breakers

End state: when a dependency fails, callers stop paying its timeout within seconds, the product still responds, and calls resume without a surge once it recovers.

## Decide whether you need one

A breaker helps when calls fail *slowly* and a useful answer exists without the dependency. If the dependency is mandatory and fails fast, a breaker merely changes the error. If the trouble is concurrency rather than failure, use a bulkhead. Always set a timeout first: a breaker counts completed calls, so calls that hang for ever never open it.

## Workflow

1. **Scope one breaker per independently failing unit**: per host, shard or region, not one per service name. A shared breaker over ten shards turns 10% failure into 100%.
2. **Classify outcomes.** Count timeouts, connection errors and 5xx. Do not count 4xx validation errors, or a client sending bad input can open the circuit for everybody. Treat 429 as a signal to slow down, handled by retry and rate logic.
3. **Count slowness as failure.** In resilience4j the slow-call threshold defaults to 60 seconds, which amounts to disabled. Set it just above the dependency's p99.
4. **Set window and minimum volume from real traffic.** resilience4j requires 100 calls before evaluating and Polly v8 requires 100 within 30 s; an instance making 20 calls a minute would never trip. Size from per-instance rate, because state is local to each process.

   ```yaml
   resilience4j:
     circuitbreaker:
       instances:
         recommendations:
           slidingWindowType: TIME_BASED
           slidingWindowSize: 30
           minimumNumberOfCalls: 20
           failureRateThreshold: 50
           slowCallDurationThreshold: 800ms
           slowCallRateThreshold: 50
           waitDurationInOpenState: 15s
           permittedNumberOfCallsInHalfOpenState: 5
           ignoreExceptions:
             - com.example.InvalidRequestException
   ```

5. **Define open-state behaviour per call site**: cached value, omitted section, queued work, or an immediate 503 with a clear code. Decide it with the product owner.
6. **Add jitter to the open duration** where the library permits, so a thousand instances do not probe together.
7. **Publish state changes and rejected-call counts**, and alert on open for longer than a few minutes, not on each transition.

## Order with other policies

Put the timeout innermost and the breaker around it, with retry outside the breaker and rejected calls marked non-retryable. resilience4j's default decoration is `Retry(CircuitBreaker(RateLimiter(TimeLimiter(Bulkhead(call)))))`; make sure retry ignores `CallNotPermittedException` or it spins on an open circuit.

## Pitfalls

- **Envoy "circuit breakers" are concurrency limits**: `max_connections`, `max_pending_requests` and `max_requests` default to 1024 and `max_retries` to 3. The error-driven part is called outlier detection.
- **Half-open stuck.** With `maxWaitDurationInHalfOpenState` at 0, resilience4j waits indefinitely for its trial calls. If they never complete, neither does recovery.
- **No background transition.** By default the move from open to half-open happens on the next call, so an idle service displays "open" long after recovery.
- **Masking.** A fallback served for weeks looks healthy. Count degraded responses in the SLI.
- **Breaker on writes with unknown outcome.** Opening after a timeout says nothing about whether the write landed; idempotency still decides whether it can be repeated.

## Verify

- With a fault proxy, add 5 s latency: the breaker opens within the window and caller p99 returns to near normal.
- Fail one shard only; requests to the others are unaffected.
- Restore it and watch the dependency's request rate climb gradually rather than step to full.
- Send a burst of 400s and confirm that the state stays closed.

## References

- [resilience4j CircuitBreaker](https://resilience4j.readme.io/docs/circuitbreaker)
- [Polly circuit breaker strategy](https://www.pollydocs.org/strategies/circuit-breaker.html)
- [Envoy circuit breaking](https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/upstream/circuit_breaking)
