---
name: define-semantic-metrics-layer
description: Define business metrics once with grain, filters, time dimension and join paths, using dbt MetricFlow or a similar layer, and reconcile them with existing reports. Use when teams report different revenue numbers, when ratios are averaged wrongly, when distinct counts are summed, or when migrating measures and type_params to the newer dbt metrics YAML. Not for warehouse tables; see model-dimensional-warehouse.
license: MIT
metadata:
  subcategory: analytics
  technologies: dbt, metricflow, sql
  stage: design
  level: senior
  environment: data warehouse
  tools: dbt, metricflow cli
  outputs: metric definitions, reconciliation report, change process
  related: model-dimensional-warehouse, structure-dbt-projects, test-and-document-dbt-models, design-dashboards-for-decisions, define-slis-and-slos
  version: '1.0'
  provenance: original
---

# Define a semantic metrics layer

End state: each metric has one definition in version control, an owner, and a query result that matches the reference report. Tools ask for the metric by name rather than rewriting its SQL.

## Workflow

1. **Collect the competing versions.** For each disputed metric get the SQL behind every report. Differences are nearly always in four places: filter (test accounts, refunds), date column (ordered or paid), time zone, and what is counted.
2. **Settle the definition with its owner** and write it as a sentence, including exclusions. If both versions are useful, give them two names. Do not hide the choice in a parameter.
3. **Start with 5-10 metrics** that appear in executive reports. Leave exploratory ones out.
4. **Define simple metrics next to the model, and derived ones on top.** This YAML form needs dbt 1.12 or v2. Older projects use top-level `semantic_models` with `measures`.

   ```yaml
   models:
     - name: fct_orders
       semantic_model:
         enabled: true
       agg_time_dimension: ordered_at
       columns:
         - name: order_id
           entity:
             type: primary
             name: order
         - name: customer_id
           entity:
             type: foreign
             name: customer
         - name: ordered_at
           granularity: day
           dimension:
             type: time
       metrics:
         - name: revenue
           type: simple
           agg: sum
           expr: amount_usd
         - name: order_count
           type: simple
           agg: count
           expr: 1

   metrics:
     - name: average_order_value
       type: ratio
       numerator: revenue
       denominator: order_count
   ```

5. **Reconcile** before publishing, at the total and for one split such as region and month.
6. **Move one dashboard at a time**, and delete the old calculation when it moves.

## Metric types that go wrong

| Metric | Rule |
|---|---|
| Ratio, average | Divide after aggregating. The average of daily ratios is another number |
| Distinct users | Not additive over days or segments. Compute at the requested grain, or store mergeable sketches |
| Balance, stock, open tickets | Additive across accounts, not over time. Declare as non-additive with "last" over the time window |
| Rolling 7 or 28 days | Needs a date spine, or days without activity disappear |
| Conversion | State the window and whether the denominator is users or sessions |

## Pitfalls

- **Missing periods are absent, not zero.** A line chart joins across the gap. Use `join_to_timespine` with `fill_nulls_with: 0` where zero is the truth.
- **Dimensions reached through a fan-out join inflate sums.** Join only towards an entity that is unique on the other side.
- **"This month" compared with "last month"** needs equal elapsed days.
- **The BI tool aggregates again.** A tool that sums a returned ratio undoes the work. Send it additive parts or turn off its aggregation.
- **Changed definitions rewrite history.** Announce the date, show old and new for one period, and use a new name when the meaning changes.
- **`mf` and `dbt sl` are different entry points.** The first is the locally installed MetricFlow, the second runs through the dbt platform.

## Verify

- `mf validate-configs` passes in CI.
- `mf query --metrics revenue --group-by metric_time__month` equals the finance report for three closed months.
- The total equals the sum over a dimension for additive metrics, including its NULL group. For distinct counts it should *not*, which confirms they are computed correctly.
- Search BI tools for the raw table names. Remaining hits are definitions not yet migrated.

## References

- [dbt: latest metrics YAML spec](https://docs.getdbt.com/docs/build/latest-metrics-spec)
- [MetricFlow commands](https://docs.getdbt.com/docs/build/metricflow-commands)
- [Ratio metrics](https://docs.getdbt.com/docs/build/ratio)
- [MetricFlow join logic](https://docs.getdbt.com/docs/build/join-logic)
