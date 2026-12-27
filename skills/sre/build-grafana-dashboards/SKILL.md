---
name: build-grafana-dashboards
description: Build Grafana dashboards that answer incident questions quickly, stay fast, and are managed as code. Use when a dashboard has sixty panels nobody reads, takes thirty seconds to load, shows different values at different zoom levels, breaks when moved between Grafana instances, or loses UI edits after provisioning.
license: MIT
metadata:
  subcategory: observability
  technologies: grafana, prometheus
  stage: implement
  level: mid
  environment: grafana
  tools: grafana, git
  outputs: service dashboard, provisioning config, panel conventions
  related: write-promql-queries, define-slis-and-slos, write-operational-runbooks, control-metric-cardinality
  version: '1.0'
  provenance: original
---

# Build Grafana dashboards

End state: opening the dashboard linked from an alert shows within ten seconds whether users are affected, since when, and which row to read next.

## Workflow

1. **Write the question each row answers**, and delete any panel without one. A workable service layout, top to bottom: objective and remaining budget; rate, errors, duration by route; dependencies as seen by this service; saturation of the scarce resource; runtime internals, collapsed.
2. **Give panels meaning without a legend.** Title with the statement and unit ("Checkout errors, % of requests"), draw the objective as a threshold line, and state what to do in the panel description.
3. **Mark change.** Add annotation queries for deploys, flag flips and scaling events. Correlating a step in a graph with a release is the most common diagnosis there is.
4. **Use `$__rate_interval` in every `rate`**, and set the scrape interval on the data source to its true value. The default assumes 15 s; with 60 s scrapes, zoomed-in panels turn blank.
5. **Limit the template variables** to environment, cluster and service. Populate them from a small metric, such as `label_values(up{env="$env"}, job)`, because a variable query over a large histogram slows every load.
6. **Make variables multi-select safe** by using `=~"$service"`. With `=`, choosing two values matches nothing.
7. **Speed it up**: collapse rows (closed rows do not query), use recording rules for anything summing more than a few thousand series, set Min interval, and stretch auto-refresh to a minute or more.
8. **Export and provision.** Keep the definition in Git, through Git Sync (generally available from Grafana 13), Terraform, or file provisioning. Give each dashboard a fixed `uid` so alert links survive re-creation.

   ```yaml
   apiVersion: 1
   providers:
     - name: services
       folder: Services
       type: file
       disableDeletion: true
       allowUiUpdates: false
       options: {path: /var/lib/grafana/dashboards}
   ```

## Decisions

| Data | Panel |
|---|---|
| Latency distribution over time | Heatmap; it exposes two populations that a p99 line merges |
| "Are we fine now" | Stat with threshold colour and sparkline |
| Many similar series | Table sorted by value, or `topk`, not 200 lines |
| Share under objective | Time series fixed at a useful range such as 99 to 100%, stated in the title |

## Pitfalls

- **`topk` in a graph** picks winners at each step, so the panel can draw far more than k series. Use an instant query in a table.
- **`allowUiUpdates: true`** lets people save, then the next file change overwrites their work without warning. Leave it false and export edits to Git.
- **Schema mismatch.** Grafana 13 moves dashboards to schema v2, which must be provisioned in the Kubernetes resource format with a matching `apiVersion`. Choose the Classic model on export when an older instance must read it.
- **Null as zero** turns a missing scrape into a fake outage or a fake recovery. Leave gaps visible.
- **Automatic axes** make a change from 0.01% to 0.02% look like a disaster.
- **Red and green alone** are indistinguishable to many readers; add text or shape.

## Verify

- Hand the link to someone off the team during a rehearsed fault and time how long they take to name the failing dependency.
- Check panels at 1 hour, 24 hours and 30 days. Values at a shared timestamp should be close, and none should be blank.
- In the browser's network panel, no query runs longer than 2 s at the default range.
- Load the exported file into a clean instance: every panel resolves its data source.

## References

- [Grafana dashboard best practices](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/best-practices/)
- [Grafana provisioning](https://grafana.com/docs/grafana/latest/administration/provisioning/)
- [Prometheus template variables and $__rate_interval](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/)
