---
name: control-metric-cardinality
description: Find which metrics and labels create runaway time series, cut them at the right layer, and add limits that stop recurrence. Use when Prometheus memory climbs or it OOMs after a deploy, a custom-metrics bill jumps, queries fail with "query processing would load too many samples", or someone adds user_id as a label. Not for sharding or remote storage; see scale-prometheus-storage.
license: MIT
metadata:
  subcategory: observability
  technologies: prometheus, opentelemetry
  stage: optimize
  level: mid
  environment: prometheus
  tools: promtool, prometheus http api
  outputs: cardinality report, relabel rules, scrape limits
  related: scale-prometheus-storage, write-promql-queries, instrument-services-with-opentelemetry, build-grafana-dashboards
  version: '1.0'
  provenance: original
---

# Control metric cardinality

End state: the few labels responsible for most series are identified and removed at the source, and a bad deploy fails its own scrape instead of taking down monitoring.

## Workflow

1. **Rank offenders.** The status endpoint is cheap even on a struggling server:

   ```bash
   curl -s "$PROM_URL/api/v1/status/tsdb?limit=20" | jq '.data | {seriesCountByMetricName, labelValueCountByLabelName}'
   ```

   Offline, `promtool tsdb analyze DATA_DIR` also lists label pairs with the highest churn.
2. **Separate cardinality from churn.** High active series and high *new* series need different fixes. Churn comes from labels that change on every deploy (pod name, image SHA, container ID) and hurts the index and long queries.

   ```promql
   topk(10, sum by (job) (sum_over_time(scrape_series_added[1h])))
   topk(10, sum by (job) (scrape_samples_post_metric_relabeling))
   ```

3. **Find the guilty label** within a metric by counting distinct values:

   ```promql
   count(count by (path) (http_requests_total))
   ```

4. **Estimate before approving a label.** Series equal the product of label values times instances times, for a classic histogram, buckets plus three (`+Inf`, sum and count). 5 methods x 40 routes x 8 codes x 15 series x 50 pods is 1.2 million, from labels that each look harmless.
5. **Cut at the closest layer to the source.**

   - Code: replace raw paths with route templates, error strings with an error class, IDs with a trace exemplar.
   - OpenTelemetry SDK: a View that keeps only chosen attribute keys.
   - Scrape: `metric_relabel_configs`, which stops storage though the target still pays to expose it.

   ```yaml
   scrape_configs:
     - job_name: checkout
       sample_limit: 20000
       label_value_length_limit: 200
       static_configs: [{targets: ["checkout:9090"]}]
       metric_relabel_configs:
         - source_labels: [__name__, le]
           regex: 'http_request_duration_seconds_bucket;(0\.005|0\.025|7\.5)'
           action: drop
   ```

6. **Consider native histograms** for latency. One series replaces every `le` bucket. They are stable from Prometheus 3.8 but need `scrape_native_histograms: true` and a client that exposes them.
7. **Alert on growth** of `prometheus_tsdb_head_series`, and at 80% of a job's `sample_limit`.

## Pitfalls

- **`labeldrop` on a label that distinguished series** makes them collide. Prometheus reports duplicate samples and keeps one of them, giving wrong counters rather than a sum. Aggregate in the application or with a recording rule.
- **`sample_limit` fails the whole scrape.** `up` goes to 0 and all metrics of that target vanish, not just the surplus. That is the intended blast radius, but on-call must recognise it.
- **Memory does not fall at once.** Old series stay in the head block until compaction, up to about three hours after the fix. A restart replays the WAL and brings them back.
- **`info`-style labels on every metric.** Put version and commit on one `build_info` series and join when needed.
- **Orphaned alerts.** Dropping a metric used by an alert makes the alert silently never fire. Search rules and dashboards first.

## Verify

- Record head series, resident memory and per-metric counts before and after. The target metric's count drops as the estimate predicted.
- Deploy a test target exceeding `sample_limit`; the server's own memory stays flat and the limit alert names the job.
- Confirm affected rules still return data with `promtool query instant`.

## References

- [Prometheus HTTP API: TSDB stats](https://prometheus.io/docs/prometheus/latest/querying/api/)
- [Prometheus configuration: scrape limits](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus instrumentation practices](https://prometheus.io/docs/practices/instrumentation/)
