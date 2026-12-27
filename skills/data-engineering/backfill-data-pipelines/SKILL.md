---
name: backfill-data-pipelines
description: Recompute historical partitions safely after a bug fix, new column or new pipeline, with a cost estimate, shadow output, throttling and a validated swap. Use when asked to reprocess months of data, when a backfill starves daily jobs, when history no longer matches after a logic change, or for airflow backfill and dbt event-time ranges. Not for in-place OLTP updates; see backfill-large-tables-safely.
license: MIT
metadata:
  subcategory: pipelines
  technologies: airflow, dbt, spark
  stage: operate
  level: senior
  environment: data warehouse or lakehouse
  tools: airflow cli, dbt, sql client
  outputs: backfill plan, cost estimate, comparison report, swap and rollback steps
  related: design-idempotent-batch-pipelines, author-reliable-airflow-dags, backfill-large-tables-safely, build-incremental-data-loads, compact-and-maintain-table-formats
  version: '1.0'
  provenance: original
---

# Backfill data pipelines

End state: history is recomputed with one known code version, consumers move from old to new numbers at a single announced moment, and the old numbers can be restored.

## Workflow

1. **Confirm the inputs still exist** for the entire range. Kafka retention, raw-bucket lifecycle rules and expired table snapshots are the usual gaps. Find the oldest usable date before promising anything.
2. **Check that the job is idempotent per slice.** If it appends, stop and fix that first.
3. **Price it.** Run one typical and one peak slice, then multiply bytes scanned and compute time. Include downstream tables that must be rebuilt.
4. **Map what depends on the output.** Incremental children do not notice rewritten history. List each and its own range. Rolling 28-day metrics need 27 extra days beyond the corrected range.
5. **Write to a shadow table** when values will visibly change or the range takes more than one quiet window. Overwrite in place only for additive columns or tables nobody reads.
6. **Throttle.** Give the backfill its own pool, queue or warehouse, start with 2-3 concurrent slices, and watch the daily run's start delay.
7. **Order the slices newest first** so recent data is right early, unless a slice reads the previous slice's output, in which case go oldest first and serially.
8. **Compare, then swap** by view or table rename, and tell consumers when and by how much numbers move.

## Commands

Airflow 3 replaced `airflow dags backfill` with a scheduler-managed command:

```bash
airflow backfill create --dag-id load_orders \
  --from-date 2024-01-01 --to-date 2024-12-31 \
  --reprocess-behavior completed \
  --max-active-runs 3 --run-backwards --dry-run
```

`--reprocess-behavior none` creates only missing runs, `failed` adds failed ones and `completed` redoes everything. For a logic fix you need `completed`; with `none`, the backfill finishes at once and changes nothing. Its `--max-active-runs` is separate from the DAG's own limit, so together they can exceed what you intended.

For dbt microbatch models both bounds are required, and they are read as UTC:

```bash
dbt run --select fct_orders+ --event-time-start "2024-01-01" --event-time-end "2024-07-01"
```

## Pitfalls

- **Today's dimension joined to old facts.** Recomputing 2024 with the current customer region rewrites history in a way nobody asked for. Join as of the event date.
- **Overlap with the live job.** Exclude the current and previous slice, or the two writers conflict or overwrite one another.
- **Code moves mid-backfill.** A deploy halfway through leaves two logics in one table. Pin the image or commit, and record it in a column or in the run configuration.
- **Side effects replay.** Notifications, exports and reverse-ETL steps must be disabled by a flag, or customers receive two years of emails.
- **Rewrites double storage** in versioned tables until snapshots expire, and may trigger a flood of change events for downstream readers.

## Verify

- Per slice: row count, distinct keys and main sums, old versus new. Every difference is explained by the fix. An unexplained slice blocks the swap.
- Slices outside the affected range are identical.
- No gaps: join a calendar to the output and list missing dates.
- Daily runs met their normal finish time during the backfill.

## Rollback

Keep the previous table or snapshot until one full reporting cycle has passed. Iceberg can return with `CALL catalog.system.rollback_to_snapshot('db.t', SNAPSHOT_ID)`, provided snapshot expiry has not removed it, so suspend expiry on the table for the duration.

## References

- [Airflow backfill](https://airflow.apache.org/docs/apache-airflow/stable/core-concepts/backfill.html)
- [dbt microbatch backfills](https://docs.getdbt.com/docs/build/incremental-microbatch#backfills)
- [Iceberg Spark procedures](https://iceberg.apache.org/docs/latest/spark-procedures/)
