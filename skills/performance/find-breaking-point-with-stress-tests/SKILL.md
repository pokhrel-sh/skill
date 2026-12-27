---
name: find-breaking-point-with-stress-tests
description: Increase load in steps until the system degrades, identify the limiting resource and check that it recovers when load drops. Use when asked how much traffic a service can take, when setting autoscaling or rate limits, when a system stays broken after a spike has passed, or before a high-traffic event. Not for long steady runs; see run-soak-tests.
license: MIT
metadata:
  subcategory: load
  technologies: any
  stage: test
  level: senior
  environment: staging, backend service
  tools: load generator, metrics store
  outputs: capacity curve, limiting resource, safe operating limit, recovery result
  related: design-realistic-load-tests, implement-load-shedding, forecast-service-capacity, model-capacity-with-queueing-theory, run-chaos-experiments
  version: '1.0'
  provenance: original
---

# Find the breaking point with stress tests

Three results are wanted: the rate at which the service stops meeting its target, the resource that stops it, and proof that it returns to health unaided.

## Baseline

Run at normal production rate for ten minutes. Record goodput (successful responses inside the latency target), p99, and CPU, memory, pool and queue figures for the service and every dependency. The same columns are filled at each later step.

## Workflow

1. **Agree on limits first**: environment, time window, abort conditions, someone with a stop button, and notice to owners of shared dependencies. Production stress tests need explicit approval.
2. **Hold autoscaling at a fixed size** for the first run, to learn the capacity of one unit. Test scaling separately, or the two effects blur.
3. **Step the arrival rate** by 10 to 20% of expected capacity, and hold each step long enough for queues and garbage collection to settle, usually 3 to 5 minutes. A continuous ramp hides delayed collapse and reads too high.
4. **Plot goodput and p99 against offered rate.** The knee is where p99 bends upwards while goodput still rises. The peak is where goodput stops rising. Beyond it, a healthy system stays flat and an unhealthy one falls.
5. **Name the limiter at the knee.** Look for the first resource that went flat while load rose: CPU quota, database connections, thread pool, a lock, IOPS, NAT ports, a third-party quota. If every host resource has headroom, suspect a pool or a lock.
6. **Keep going past the peak** for two steps, then **drop straight to normal load** and time the recovery.
7. **Fix, raise or protect** the limiter, then repeat. The next bottleneck is usually close behind.

## Decisions

- **Safe operating limit**: the knee, less the loss of one failure domain, less the largest rise that can occur during one scaling delay. With three zones, that is at most two thirds of the knee.
- **Shed or scale**: if load can double faster than new capacity becomes ready, you need shedding at the knee as well as autoscaling.
- **Autoscaling metric**: choose the limiter you found. Scaling on CPU when the limiter is connections makes matters worse.

## Pitfalls

- **Systems that stay down.** Retries, cold caches or reconnect storms can keep load above capacity after the trigger ends. If recovery needs a restart, that is the most important finding of the test.
- **Throughput that counts errors.** Fast 503s look like record performance. Plot goodput.
- **Generator limits mistaken for the server's**: ephemeral ports run out near 28,000 connections per destination with Linux defaults.
- **Protective layers in front**: a WAF, CDN or rate limiter may be what broke. Decide whether it is in scope.
- **Extrapolating from one node to twenty** ignores shared databases and coordination. Measure at two sizes at least.

## Verify

- The knee reproduces within about 10% on a second run at another time of day.
- Removing or raising the named limiter moves the knee. If nothing changes, the diagnosis was wrong.
- After the drop to normal, p99 and error rate return to baseline within minutes with nobody intervening.
- Capacity curve before and after each fix is stored with commit, instance size and dataset.

## References

- [Google SRE book: addressing cascading failures](https://sre.google/sre-book/addressing-cascading-failures/)
- [Metastable Failures in Distributed Systems (Bronson et al.)](https://sigops.org/s/conferences/hotos/2021/papers/hotos21-s11-bronson.pdf)
- [Universal Scalability Law](https://www.perfdynamics.com/Manifesto/USLscalability.html)
