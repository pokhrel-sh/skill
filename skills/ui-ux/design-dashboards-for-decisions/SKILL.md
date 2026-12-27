---
name: design-dashboards-for-decisions
description: Design a business or product dashboard around the decisions it triggers, selecting few metrics with targets, comparisons, freshness and drill-down paths. Use when a dashboard has 20 tiles nobody opens, when numbers lack context, when two dashboards disagree, or when asked for an "overview page" with no stated reader. Not for telemetry panels; see build-grafana-dashboards. Not for picking chart types; see design-data-visualizations.
license: MIT
metadata:
  subcategory: components
  technologies: any
  stage: design
  level: mid
  environment: any
  tools: usage analytics, bi tool
  outputs: decision table, metric definitions, dashboard layout
  related: design-data-visualizations, build-grafana-dashboards, define-semantic-metrics-layer, design-data-tables, establish-visual-hierarchy
  version: '1.0'
  provenance: original
---

# Design dashboards for decisions

End state: every tile maps to an action someone would take, shows whether the value is good, and says how fresh it is.

## Workflow

1. **Fill in the decision table with the reader** before opening a tool. A metric that cannot complete its row is left off.

   | Metric | Who acts | Threshold | Action | Cadence |
   |---|---|---|---|---|
   | Trial-to-paid, weekly cohort | Growth lead | Below 12% for 2 weeks | Pause campaign, review onboarding | Weekly |

2. **Pick one type.** Operational (now, by minute, on a wall), analytical (explore, by day, with filters) or strategic (versus target, by month). Mixing the types is the usual reason a page grows to 25 tiles.
3. **Choose five to nine tiles.** Order by the question sequence: are we fine, where is it wrong, why.
4. **Give every number three companions**: comparison (target, previous period or same weekday last week), direction with good or bad encoded, and time range.
5. **Define each metric in one place**: formula, filters, time zone, owner. Link it from the tile. Reuse the same definition in every report.
6. **Show freshness** as "Data to 14:05 UTC" on the page, and change the tile's appearance when the data is older than its expected interval.
7. **Provide the next click**: each tile leads to the segment breakdown, then to the records behind it, keeping the filters.
8. **Choose the default view** so that a reader who touches nothing gets the answer. Filters belong at the top, few, and visible in the URL.

## Decisions

- **Single number** if there is a target and a threshold. **Line** if the shape over time matters. **Table** if the reader will look up a name.
- **Median and 95th percentile** instead of mean for durations, sizes and spend, which are skewed.
- **Rate and its denominator together.** A conversion of 50% from four visits should look different from 12% of 40,000.
- **An alert, not a dashboard**, when someone must react within the hour. No one watches a page reliably.
- **A weekly written summary** when the reader opens it less than twice a month.

## Pitfalls

- **The incomplete current period.** Today or this month is plotted as a plunge. Drop it, or draw it dashed and labelled partial.
- **Week-on-week comparison across a holiday.** Offer the same week last year.
- **Red for any decrease.** Falling churn is good. Encode desirability rather than sign, plus an arrow or word for people who cannot separate red and green.
- **Gauges and 3D dials** take a tile to show one value with no history.
- **Totals that do not add up** because of distinct counts across segments. Say so next to the figure.
- **Every request appended.** Set a tile limit. Adding one means naming the one to remove.
- **Averages of averages** when rolling up per-region rates; recompute from numerators and denominators.

## Verify

- Give a target reader ten seconds with a live capture, then ask "is anything wrong, and what would you do?" The answer matches the decision table.
- Reconcile each headline figure with a direct query on source data for one closed period.
- Stop the pipeline in a test environment. Stale tiles visibly change.
- After 30 days, check views per intended reader and which drill-downs were used. Remove tiles nobody acted on.

## References

- [Google SRE Book: Monitoring distributed systems](https://sre.google/sre-book/monitoring-distributed-systems/)
- [WCAG 2.2: Use of Color](https://www.w3.org/WAI/WCAG22/Understanding/use-of-color.html)
