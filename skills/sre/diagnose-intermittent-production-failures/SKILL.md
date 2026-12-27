---
name: diagnose-intermittent-production-failures
description: Isolate failures that hit a small share of production requests and cannot be reproduced locally, by comparing failing with passing traffic and testing fixes statistically. Use when 1% of requests fail at random, errors come and go, one customer sees problems others do not, or retrying always works. Not for flaky code under a debugger (debug-heisenbugs-and-intermittent-failures) or packet-level faults (investigate-intermittent-network-problems).
license: MIT
metadata:
  subcategory: diagnosis
  technologies: any
  stage: debug
  level: senior
  environment: production
  tools: log queries, tracing backend, metrics backend
  outputs: failure population comparison, confirmed cause, proof of fix
  related: debug-heisenbugs-and-intermittent-failures, investigate-intermittent-network-problems, diagnose-latency-spikes, diagnose-tcp-connection-problems, design-structured-logging
  version: '1.0'
  provenance: original
---

# Diagnose intermittent production failures

End state: "random" is replaced by a condition that predicts failure, and the fix is supported by enough clean traffic to be believed.

## Workflow

1. **Define the failure precisely** and get the rate per minute for a week: one exact error signature, not "errors". Several different faults often share one symptom and cancel out each other's patterns.
2. **Look at the fraction.** It is a clue:

   | Share or shape | Suspect |
   |---|---|
   | Close to 1/N, N = replicas, zones or DNS records | One bad member |
   | Grows until restart, then zero | Leak, exhausted pool, stale credentials or cache |
   | Bursts at fixed clock times | Cron, backup, log rotation, certificate or token refresh |
   | Only just after deploys or scale-in | Shutdown or readiness handling |
   | Only after idle periods | Connection closed by a middlebox or the server |
   | Scales with the square of load | Race between concurrent requests |

3. **Compare populations.** Take 200 failing and 2,000 passing requests and count each attribute: host, zone, version, tenant, client version, connection reuse, payload size, flag state, shard, elapsed time since process start. The attribute whose distribution differs most is the lead. Without such fields, add them first; an hour of extra logging beats a week of theories.
4. **Test the lead by intervention, not correlation.** Drain the suspected host, pin a tenant, turn off keep-alive for one instance. If the rate follows, you have it.
5. **Read one failure completely** end to end: exact timestamps on both sides, trace, host-level metrics at that second. Skew between machines can invert the order of events, so check clock offset first.
6. **Raise the odds in a safe place**: replay captured traffic, multiply concurrency, add latency between the two suspected steps, shrink pools and timeouts.

## Pitfalls

- **"It went away."** Restarts and deploys reset leaks and pools. Note the process age at each onset before declaring victory.
- **Retries hiding the true rate.** Measure first-attempt failures at the client; the server may never have seen some requests.
- **Survivorship in logs.** Requests killed by OOM, a proxy timeout or a connection reset leave no application log. Compare load balancer counts with application counts.
- **Sampled traces** probably dropped the case you need. Temporarily keep all errors for the affected route.
- **Fifty dimensions compared at once** will throw up one accidental match. Confirm any lead on a second day of data.
- **Aggregated health.** A dashboard averaging 40 pods shows 99.8% while a single pod fails half its requests.

## Verify

- Compute the required evidence. After zero failures in n trials, the 95% upper bound on the rate is about 3/n. A fault at 0.1% needs some 3,000 clean attempts under the *same* conditions, more for bursty ones.
- Toggle the fix off for one instance and see the failure return there only.
- Add a detector for the underlying condition (a skewed host, a stale connection), not simply for the error text.

## References

- [Google SRE Book: Effective troubleshooting](https://sre.google/sre-book/effective-troubleshooting/)
- [Google SRE Book: Monitoring distributed systems](https://sre.google/sre-book/monitoring-distributed-systems/)
