---
name: write-promql-queries
description: Write and debug PromQL that stays correct through counter resets, missing series, label mismatches and histogram maths. Use when a rate looks too low or spiky, histogram_quantile returns NaN, an error ratio shows no data instead of zero, a join says "found duplicate series", or queries broke after upgrading to Prometheus 3. Not for paging thresholds; see write-burn-rate-alerts.
license: MIT
metadata:
  subcategory: observability
  technologies: prometheus, promql
  stage: implement
  level: mid
  environment: prometheus
  tools: promtool, prometheus ui
  outputs: verified queries, recording rules, rule unit tests
  related: write-burn-rate-alerts, control-metric-cardinality, build-grafana-dashboards, define-slis-and-slos
  version: '1.0'
  provenance: original
---

# Write PromQL queries

End state: each query returns the right number with zero traffic, with zero errors, across a restart and across a deploy, and a unit test shows it for the ones that alert.

## Workflow

1. **Rate, then aggregate.** `sum(rate(x[5m]))` is right. Aggregating first hides counter resets, and each restart then looks like a huge spike or dip.
2. **Size the range to at least four scrape intervals.** `rate` needs two samples inside the window; a 1m range on a 30s scrape goes blank after one missed scrape. In Grafana use `$__rate_interval`.
3. **Make ratios survive absence.** A counter with labels does not exist until its first increment, so zero errors means no series, and the division returns nothing.

   ```promql
   (sum by (service) (rate(http_requests_total{code=~"5.."}[5m]))
     or 0 * sum by (service) (rate(http_requests_total[5m])))
   / sum by (service) (rate(http_requests_total[5m]))
   ```

   `or vector(0)` works only for label-less results. With `by (service)` it adds a stray unlabelled series instead.
4. **Keep `le` when aggregating classic histograms.**

   ```promql
   histogram_quantile(0.99, sum by (le, service) (rate(http_request_duration_seconds_bucket[5m])))
   ```

   Native histograms have no `le` or `_bucket`: `histogram_quantile(0.99, sum by (service) (rate(http_request_duration_seconds[5m])))`.
5. **For objectives, count buckets rather than estimating quantiles**: the share under 500 ms is `sum(rate(..._bucket{le="0.5"}[5m])) / sum(rate(..._count[5m]))`.
6. **Join metadata with an explicit side.**

   ```promql
   sum by (namespace, pod) (rate(container_cpu_usage_seconds_total{container!=""}[5m]))
     * on (namespace, pod) group_left (node) kube_pod_info
   ```

   "Found duplicate series" means the "one" side is not unique. Fix it with `max by (namespace, pod, node)` around that side, not with `ignoring`.
7. **Record what is slow or shared**, named `level:metric:operation`, and test it with `promtool test rules`.

## Pitfalls

- **`le="1"` finds nothing on Prometheus 3.** Integer bucket and quantile labels are normalised to `le="1.0"` at ingestion. Rules copied from version 2 go quiet.
- **Prometheus 3 ranges exclude the left edge.** A subquery like `x[1m:1m]` now yields one point, so a `rate` over it is empty. Widen it to `[2m:1m]`.
- **Fractional increases.** `increase` extrapolates to the window edges, so 3 real events can display as 3.4. Recent versions accept `increase(x[5m] anchored)` for exact differences.
- **Quantiles saturate** at the highest finite bucket. A flat p99 of exactly 10 means "10 s or more".
- **Never average percentiles** over instances; the result matches no user's experience.
- **`irate` in alerts** looks at the last two samples only, so evaluation timing decides whether it fires.
- **Comparisons filter.** `a > 5` drops series instead of returning 0. Use `> bool 5` when you want 0 or 1.
- **`absent()` returns labels only from equality matchers**, so an alert on it may arrive without the service name.

## Verify

- `promtool check rules rules.yaml` for syntax, then a unit test including a counter reset (`'0+10x10 0+10x10'`) and a series that starts late (`'_x10 0+1x20'`).
- Evaluate numerator and denominator separately and compare label sets before trusting a division.
- Compare against an independent count, such as access-log lines for the same five minutes.

## References

- [Prometheus query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [PromQL operators and vector matching](https://prometheus.io/docs/prometheus/latest/querying/operators/)
- [Prometheus 3 migration guide](https://prometheus.io/docs/prometheus/latest/migration/)
- [Unit testing rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/)
