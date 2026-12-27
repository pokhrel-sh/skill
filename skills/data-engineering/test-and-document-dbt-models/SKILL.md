---
name: test-and-document-dbt-models
description: Add dbt data tests, unit tests, contracts and documentation where they catch real faults, with severity thresholds and affordable CI. Use when dbt tests pass but numbers are wrong, when hundreds of warnings are ignored, when tests on large tables are slow, when testing incremental logic, or when "arguments" deprecation warnings appear. Not for checks outside dbt; see validate-data-quality-with-expectations.
license: MIT
metadata:
  subcategory: analytics
  technologies: dbt, sql
  stage: test
  level: mid
  environment: data warehouse
  tools: dbt
  outputs: test plan per layer, unit tests, severity rules, column documentation
  related: structure-dbt-projects, validate-data-quality-with-expectations, monitor-data-freshness-and-volume, evolve-dataset-schemas, define-semantic-metrics-layer
  version: '1.0'
  provenance: original
---

# Test and document dbt models

End state: each important model has a grain test, a reconciliation, and unit tests for its difficult logic. A failing test means somebody acts.

## Workflow

1. **Test the grain** of every mart with `unique` and `not_null` on the key. That catches most join fan-out.
2. **Test source assumptions once, in staging**: accepted values, foreign keys, freshness. Repeating `not_null` in each layer adds cost and no information.
3. **Write one reconciliation per mart** as a singular test: its total against staging or the ledger, per day, within a tolerance. Column tests cannot see rows lost in an inner join.
4. **Unit-test the logic that has branches**: date maths, window functions, long `CASE`, deduplication.

   ```yaml
   unit_tests:
     - name: late_update_replaces_existing_order
       model: fct_orders
       overrides:
         macros:
           is_incremental: true
       given:
         - input: ref('stg_orders')
           rows:
             - {order_id: 1, amount: 20, updated_at: "2026-01-02"}
         - input: this
           rows:
             - {order_id: 1, amount: 10, updated_at: "2026-01-01"}
       expect:
         rows:
           - {order_id: 1, amount: 20}
   ```

5. **Set severity by consequence**, with thresholds, and scope big tables:

   ```yaml
   models:
     - name: fct_events
       columns:
         - name: customer_id
           data_tests:
             - relationships:
                 arguments:
                   to: ref('dim_customers')
                   field: customer_id
                 config:
                   where: "event_date >= current_date - 3"
                   severity: error
                   error_if: ">100"
                   warn_if: ">0"
   ```

6. **Document what the SQL cannot say**: the grain, excluded rows, units, time zone and owner. Leave out descriptions that repeat the column name.

## Pitfalls

- **Tests run after the table is replaced.** Dashboards already show the bad data. `dbt build` skips *downstream* models after an error, while separate `dbt run` and `dbt test` commands skip nothing. For critical marts, build under another name and swap after the tests.
- **In an incremental unit test, `expect` describes the rows the query produces**, before the merge. It is not the final table.
- **Unit tests need the parents' tables to exist** in the warehouse. In CI run `dbt run --select "1+my_model" --exclude my_model --empty` first to create empty direct parents.
- **With `severity: warn`, `error_if` is ignored.** Use `severity: error` and two thresholds to get both levels.
- **`relationships` under `--defer` may compare a CI table with a production parent** and report false orphans.
- **`arguments:` is required syntax going forward** and exists from 1.10.5. Older versions need the arguments directly under the test name.
- **Contracts check names and types, not precision or values.** Most warehouses enforce only `not_null`; declared primary keys are informational.

## Verify

- Break the model deliberately: remove a join condition, change `>=` to `>`. A test must fail for each. If none does, the suite is decorative.
- No test has been in warning state for more than two weeks. Fix it, change its threshold or delete it.
- `dbt test --select "test_type:unit"` runs on each pull request and is excluded from production.
- Test runtime is under a set share of total build time, for example 20%.

## References

- [Data tests](https://docs.getdbt.com/docs/build/data-tests)
- [Unit tests](https://docs.getdbt.com/docs/build/unit-tests)
- [Severity and thresholds](https://docs.getdbt.com/reference/resource-configs/severity)
- [Model contracts](https://docs.getdbt.com/docs/mesh/govern/model-contracts)
