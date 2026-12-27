---
name: design-realistic-load-tests
description: Build a load model from production traffic, with the right arrival process, request mix, data spread and dependencies, so results predict real behaviour. Use when a load test passed but production fell over, when deciding virtual users against requests per second, when test latencies look too good, or before a launch or sale. Not for tool syntax; see load-test-with-k6-or-locust.
license: MIT
metadata:
  subcategory: load
  technologies: any
  stage: test
  level: senior
  environment: staging, backend service
  tools: access logs, load generator
  outputs: load model document, test data plan, pass criteria
  related: load-test-with-k6-or-locust, find-breaking-point-with-stress-tests, run-soak-tests, model-capacity-with-queueing-theory, establish-performance-baselines
  version: '1.0'
  provenance: original
---

# Design realistic load tests

The deliverable is a load model that has been checked against reality: replayed at today's traffic level, it reproduces today's latency and resource use.

## Workflow

1. **Choose the arrival process first.** It matters more than anything else in the test.
   - **Open**: requests arrive at a rate regardless of responses. This is how independent users on the internet behave. Slowness makes queues grow.
   - **Closed**: a fixed number of clients, each waiting for a reply. This suits internal batch workers or connection-limited callers. Slowness reduces the load, so the test protects the system it should be stressing.

   Most tools default to closed. That single choice explains many "passed the test, failed at launch" cases.
2. **Derive rates from logs.** Use the busiest minute, not the daily average, and look at per-second peaks inside it. Add the growth or campaign factor explicitly.
3. **Convert users to rate** when the business speaks in users: concurrency equals arrival rate times time in system (Little's law). 5,000 people active, each acting every 20 s, is 250 requests per second, not 5,000.
4. **Reproduce the mix**, including rare expensive operations: search, export, login, bulk edits. Weight by logs. The 1% that export reports may own half the database time.
5. **Spread the data as production does.** Uniformly random IDs defeat caches; one test user makes them perfect and serialises on a single row lock. Sample keys from the real frequency distribution, and match table sizes.
6. **Include connection behaviour**: new TLS sessions per user, keep-alive, mobile latency, and clients that retry on failure.
7. **Decide on dependencies.** Get permission or stub third parties. A stub needs realistic latency spread and occasional errors, because one that answers in 1 ms hides pool exhaustion.
8. **Write pass criteria before running**: percentiles and error rate at the target rate, resource headroom, and recovery after the peak.

## Pitfalls

- **Measuring the generator.** Watch its CPU, sockets and network. If it saturates, latencies rise with an idle target. Add a second generator; the results should not change.
- **Unverified responses.** A login page or cached error returned in 5 ms counts as success. Assert on content.
- **No warm-up window**: scaling, JIT and cold caches belong in a separate test, not averaged into steady state.
- **Test traffic with side effects**: emails, payments, analytics, rate limits and warehouse data. Tag it, and give it its own tenant.
- **Staging at a tenth of the size** cannot be multiplied by ten. Locks, indexes and coordination do not scale linearly.

## Verify

- **Calibration**: at current production rates, the test gives p50, p95 and CPU per request within roughly 20% of production. Otherwise correct the model before testing higher.
- The achieved arrival rate matches the planned one through the whole run, with no dropped iterations.
- Cache hit ratios and the ten most expensive queries resemble production's.
- After the fix or launch, compare prediction and outcome and record the error for next time.

## References

- [Open Versus Closed: A Cautionary Tale (Schroeder et al.)](https://www.usenix.org/conference/nsdi-06/open-versus-closed-cautionary-tale)
- [k6: open and closed models](https://grafana.com/docs/k6/latest/using-k6/scenarios/concepts/open-vs-closed/)
- [AWS Builders' Library: using load shedding to avoid overload](https://aws.amazon.com/builders-library/using-load-shedding-to-avoid-overload/)
