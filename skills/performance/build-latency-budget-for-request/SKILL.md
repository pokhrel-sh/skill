---
name: build-latency-budget-for-request
description: Allocate a request's allowed response time across network, gateway, services and storage, then find which hop overspends. Use when an endpoint must answer within a target such as 300 ms, when every service meets its own goal but the page is slow, when adding a new dependency to a hot path, or when setting per-hop timeouts. Not for page-level or bundle limits; see set-performance-budgets.
license: MIT
metadata:
  subcategory: method
  technologies: opentelemetry, http, grpc
  stage: design
  level: senior
  environment: backend service, distributed system
  tools: distributed tracing, curl
  outputs: per-hop budget table, critical path, timeout values
  related: analyze-tail-latency, propagate-timeouts-and-deadlines, sample-distributed-traces, set-performance-budgets, batch-and-coalesce-remote-calls
  version: '1.0'
  provenance: original
---

# Build a latency budget for a request

The outcome is a table that names each hop on the critical path, its allowance and its present cost, with a reserve that nobody has spent.

## Workflow

1. **Anchor to what the caller sees**, at a stated percentile: "p95 of 300 ms at the client in the same region". Subtract network time first, since you cannot optimise it away.
2. **Count round trips.** A cold HTTPS request over TCP with TLS 1.3 spends one round trip on TCP and one on TLS before the request itself, plus DNS. At 80 ms RTT that is 240 ms before any work happens. Measure it:

   ```bash
   curl -so /dev/null -w 'dns %{time_namelookup} tcp %{time_connect} tls %{time_appconnect} ttfb %{time_starttransfer} total %{time_total}\n' "$URL"
   ```

   These are cumulative timestamps; subtract neighbours.
3. **Extract the critical path from traces**: the chain of spans that decides the end time. Parallel calls contribute only their slowest member. Work outside the path is free until it becomes the longest.
4. **Fill the table** from at least a few hundred traces near the target percentile, not from the median ones:

   | Hop | Now, p95 traces | Budget | Owner |
   |---|---|---|---|
   | Edge and TLS, reused connection | | 25 ms | platform |
   | Auth | | 10 ms | identity |
   | Service logic | | 40 ms | you |
   | Slowest parallel read | | 90 ms | catalogue |
   | Queueing and serialisation | | 25 ms | you |
   | Reserve | | 60 ms | nobody |

5. **Attack in this order**: remove a hop, run sequential hops in parallel, move work after the response, cache, and only then tune code.
6. **Derive timeouts from the remaining budget**, and pass the deadline along. A child timeout longer than its parent's does useless work after the caller has gone.
7. **Require new dependencies to buy their share** out of the reserve or from another line.

## Pitfalls

- **Percentiles do not add.** For two independent steps with exponential latency, the sum of the p99s came to 9.2 units, while the p99 of the sum was 6.6. Adding p99s over-allocates; adding medians badly under-allocates. Use measured or simulated totals.
- **Fan-out raises the bar.** If a request waits for 20 parallel calls, meeting an overall p95 needs each call to meet its limit about 99.7% of the time.
- **Untraced gaps**: connection pool waits, thread queueing, GC and serialisation appear as empty space between spans. The gap is often the largest line. Add spans around pool acquisition.
- **Clock skew** makes child spans start before their parents. Compare durations across hosts, not timestamps.
- **Retries inside a hop** consume the budget twice. One 100 ms attempt with one retry is a 200 ms line.

## Verify

- For p95 traces, the critical-path hops plus the gaps sum to the observed total within about 5%.
- Inject the budgeted delay into each dependency in turn. The end-to-end target still holds, and one step beyond it fails predictably.
- Compare the endpoint's client-side p95 before and after, under equal load.
- An alert fires per hop on its own allowance, so the owner hears before the endpoint's users do.

## References

- [OpenTelemetry: traces](https://opentelemetry.io/docs/concepts/signals/traces/)
- [curl manual: write-out timing variables](https://curl.se/docs/manpage.html#-w)
- [The Tail at Scale (Dean and Barroso)](https://research.google/pubs/the-tail-at-scale/)
