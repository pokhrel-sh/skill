---
name: orchestrate-assets-with-dagster
description: Build Dagster pipelines as partitioned software-defined assets with declarative automation, blocking checks and concurrency pools. Use when automation conditions never fire, when all runs queue forever after a cancelled run, when bad data still flows past a failed asset check, or when moving task-based DAGs to assets.
license: MIT
metadata:
  subcategory: pipelines
  technologies: dagster, python
  stage: implement
  level: mid
  environment: dagster
  tools: dagster cli, dagster ui
  outputs: asset definitions, partition scheme, checks, pool limits
  related: author-reliable-airflow-dags, backfill-data-pipelines, structure-dbt-projects, track-data-lineage, validate-data-quality-with-expectations
  version: '1.0'
  provenance: original
---

# Orchestrate assets with Dagster

End state: each table or file is an asset with a partition scheme, a rule for when it refreshes, a check that can stop consumers, and a limit on how hard it hits shared systems. Checked against Dagster 1.13.

## Workflow

1. **Model outputs, not steps.** One asset per thing somebody would query. Keep helper steps as plain functions inside the asset unless they need separate retries.
2. **Pick partitions before writing code.** Changing a partition definition later orphans the materialisation history. Daily is a reasonable start. Go hourly only if the consumer needs it, because every partition is a row to track and possibly a run to launch.
3. **Write the asset against a window**, so one run can cover one partition or fifty:

   ```python
   import dagster as dg

   daily = dg.DailyPartitionsDefinition(start_date="2026-01-01")

   @dg.asset(
       partitions_def=daily,
       backfill_policy=dg.BackfillPolicy.multi_run(max_partitions_per_run=30),
       automation_condition=dg.AutomationCondition.eager(),
       retry_policy=dg.RetryPolicy(max_retries=3, delay=30),
       pool="warehouse",
   )
   def orders_daily(context: dg.AssetExecutionContext) -> None:
       window = context.partition_time_window
       replace_slice("orders_daily", window.start, window.end)

   @dg.asset_check(asset=orders_daily, blocking=True)
   def orders_have_keys() -> dg.AssetCheckResult:
       bad = count_null_keys("orders_daily")
       return dg.AssetCheckResult(passed=bad == 0, metadata={"null_keys": bad})
   ```

4. **Switch the automation sensor on.** `default_automation_condition_sensor` is off until someone enables it in the UI under Automation, once per code location and deployment. Conditions defined in code do nothing before that.
5. **Set pool limits and slot cleanup together**, in `dagster.yaml`:

   ```yaml
   concurrency:
     pools:
       default_limit: 5
   run_monitoring:
     enabled: true
     free_slots_after_run_end_seconds: 300
   ```

## Decisions

| Need | Condition |
|---|---|
| Refresh whenever any input changes | `AutomationCondition.eager()` |
| Once per tick, after *all* inputs have updated since that tick | `AutomationCondition.on_cron("0 6 * * *")` |
| Fill each partition once its inputs exist | `AutomationCondition.on_missing()` |
| Fixed clock time whatever upstream does | A plain schedule |

## Pitfalls

- **A cancelled or failed run keeps its pool slot by default.** With a limit of 1, a single cancellation blocks that pool permanently. The setting in step 5 is the fix; the UI's concurrency page frees slots already stuck.
- **`eager` and `on_cron` look at the latest time partition only.** A late update to last Tuesday does not refresh downstream. Backfill it, or customise the condition.
- **`on_cron` waits silently.** If one upstream does not update inside the tick, the asset is not requested and no failure is raised. Pair it with a freshness policy.
- **`blocking=True` stops downstream assets only in the same run**, and only for `ERROR` severity. The bad data is already written to the checked table. Where that matters, check a staging asset and publish in a second one.
- **Turning a long-disabled sensor back on can launch thousands of runs.** Preview the affected partitions in the sensor's target section first.
- **Without `DAGSTER_HOME`, `dagster dev` uses a temporary instance**, so history and pool limits vanish on restart.

## Verify

- `dagster definitions validate` passes in CI.
- Update an upstream asset and see the downstream requested within a sensor tick, with the evaluation visible on the asset's Automation tab.
- Cancel a run holding a pool slot. The next run starts after the cleanup delay.
- Break the check on purpose and confirm the downstream asset is skipped.

## References

- [Declarative automation](https://docs.dagster.io/guides/automate/declarative-automation)
- [Concurrency pools](https://docs.dagster.io/guides/operate/managing-concurrency/concurrency-pools)
- [Asset checks](https://docs.dagster.io/guides/test/asset-checks)
- [Backfilling data](https://docs.dagster.io/guides/build/partitions-and-backfills/backfilling-data)
