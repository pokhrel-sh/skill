---
name: define-slis-and-slos
description: Choose service level indicators for real user journeys, write them as good/valid event ratios, and set targets from measured history. Use when a team asks "what should our SLO be", copies 99.99% from another service, or has green dashboards while users complain. Not for alert rules (write-burn-rate-alerts) or for what happens once the budget is spent (operate-error-budget-policies).
license: MIT
metadata:
  subcategory: objectives
  technologies: prometheus, any
  stage: design
  level: senior
  environment: any
  tools: metrics backend, load balancer logs
  outputs: SLI specifications, SLO document, recording rules
  related: write-burn-rate-alerts, operate-error-budget-policies, write-promql-queries, build-latency-budget-for-request
  version: '1.0'
  provenance: original
---

# Define SLIs and SLOs

End state: two to four indicators per user journey, each with an unambiguous query, a target the service has actually been measured against, and a named owner who can stop feature work when it is missed.

## Discover

- List the journeys users would call support about (sign in, search, pay), not the services you run. One journey often crosses six services and still needs one SLI.
- Find the measurement point closest to the user that you can trust: client telemetry, then load balancer, then application. Application metrics record nothing when the process is dead or the connection is refused, so an app-side availability SLI looks best during a total outage.
- Pull 28 days of candidate data before discussing any target.

## Workflow

1. **Specify each SLI as good events / valid events.** Write both filters in words first: "valid = POST /checkout excluding synthetic probes and 4xx except 429; good = valid, status below 500, completed in under 800 ms".
2. **Argue about the exclusions explicitly.** 429s that your own limiter sent to a customer within quota are your failures. 499 or client-cancelled requests frequently hide timeouts: users left because you were slow.
3. **Choose the shape by workload**

   | Workload | Indicator | Typical trap |
   |---|---|---|
   | Request/response | Availability plus a latency threshold ratio | Using p99 as the SLI; percentiles cannot be summed into a budget |
   | Pipeline or batch | Freshness: share of reads served from data younger than N minutes | "Job succeeded" says nothing about a job that never started |
   | Queue worker | Share of items finished within N minutes of enqueue | Timing only the handler and missing the wait |
   | Storage | Share of written objects read back intact | Durability inferred from availability |

4. **Put a histogram bucket boundary exactly on the latency threshold** before collecting. With classic histograms an 800 ms objective over buckets at 500 ms and 1 s is interpolated guesswork.
5. **Set the target from history and need.** Start slightly below what the last 28 days achieved if users were content, and above it only with funded work. Compute what it permits: 99.9% over 28 days is about 40 minutes of full outage, 99.99% about 4, which is less than most paging plus login time.
6. **Cap it by dependencies.** Three serial hard dependencies at 99.9% each give roughly 99.7% before your own faults.
7. **Record the ratio** at the measurement point and keep the raw good and valid counts, so windows can be recomputed.

   ```yaml
   groups:
     - name: checkout-sli
       rules:
         - record: sli:checkout_valid:rate5m
           expr: sum(rate(http_requests_total{job="edge",route="/checkout",code!~"4..|0"}[5m])) + (sum(rate(http_requests_total{job="edge",route="/checkout",code="429"}[5m])) or vector(0))
         - record: sli:checkout_good:rate5m
           expr: sum(rate(http_requests_total{job="edge",route="/checkout",code=~"[23].."}[5m]))
   ```

## Pitfalls

- **Averaging ratios across regions or days.** A quiet region at 90% and a busy one at 99.99% do not average to anything. Sum counts, then divide.
- **Calendar months.** The budget resets on the 1st and hides a bad 31st. Prefer a rolling 28 days, which also always holds four weekends.
- **Low traffic.** With 300 requests a day, one failure is 0.33%. Widen the window, add synthetic traffic as a separate SLI, or measure in failed users rather than requests.
- **Reusing the SLO as the contract.** Keep the external SLA looser than the internal objective so you are warned before you owe credits.

## Verify

- Replay the last three incidents through the queries. Each must consume visible budget, and a week with no complaints should consume little.
- Stop one test instance completely. The availability ratio must drop rather than show "no data".
- Ask two engineers to classify ten sampled requests as good, bad or invalid from the written spec. Disagreement means the spec is unfinished.

## References

- [Google SRE Workbook: Implementing SLOs](https://sre.google/workbook/implementing-slos/)
- [Prometheus: histograms and summaries](https://prometheus.io/docs/practices/histograms/)
