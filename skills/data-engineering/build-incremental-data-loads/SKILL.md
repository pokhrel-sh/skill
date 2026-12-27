---
name: build-incremental-data-loads
description: Load only new and changed rows with a high-water mark that does not lose data, including late commits, ties, hard deletes and schema changes. Use when an incremental table drifts from its source, when updated_at filtering misses rows, when deleted rows remain in the warehouse, or when a full reload has become too slow. Not for log-based capture; see capture-database-changes-with-debezium.
license: MIT
metadata:
  subcategory: pipelines
  technologies: sql, postgresql, dbt
  stage: implement
  level: mid
  environment: data warehouse
  tools: sql client, dbt
  outputs: incremental load, watermark table, reconciliation query
  related: capture-database-changes-with-debezium, design-idempotent-batch-pipelines, implement-slowly-changing-dimensions, monitor-data-freshness-and-volume, backfill-data-pipelines
  version: '1.0'
  provenance: original
---

# Build incremental data loads

End state: the target converges on the source without full reloads, and a scheduled reconciliation proves it.

## Discover

- Is `updated_at` set by a database trigger or by application code? Ask for bulk `UPDATE` scripts, imports and other services that write to the table without touching it.
- Its precision. MySQL `DATETIME` without a fractional part stores whole seconds, so many rows share the boundary value.
- The longest write transaction on the source. That number sets the overlap window.
- Whether rows are ever physically deleted.

## Workflow

1. **Bound both ends of the read.** Compute the upper bound on the *source* clock and hold it back by more than the longest transaction:

   ```sql
   SELECT * FROM orders
   WHERE updated_at >= :low_watermark - interval '10 minutes'
     AND updated_at <  :high_watermark;   -- source now() minus the hold-back
   ```

2. **Use `>=` with the overlap and make the write an upsert.** Reading a few rows twice is free. Skipping one is permanent.
3. **Deduplicate the batch** to one row per key, latest version first, before the `MERGE`. Two source rows matching one target row is an error in most engines and an arbitrary winner in others.
4. **Save the watermark after the target commit**, in the same transaction if the target allows it. Store the high bound you used, not `max(updated_at)` of what arrived, so that quiet periods still advance.
5. **Handle deletes** with one of: a soft-delete flag in the source, a periodic comparison of the full key list, or log-based capture.
6. **Reconcile on a schedule**: compare counts and a sum per day over the last N days, and reload the days that differ.

## Why the overlap exists

`updated_at` is usually assigned when the statement runs, but the row becomes visible when the transaction commits. A transaction that starts at 10:00 and commits at 10:07 writes rows stamped 10:00. A load at 10:05 with no overlap moves the mark past them, and they never arrive. Increasing sequences have the same problem. SQL Server exposes `MIN_ACTIVE_ROWVERSION()` as a safe upper bound for `rowversion` columns. In PostgreSQL 13+, comparing a stored `xid8` with `pg_snapshot_xmin(pg_current_snapshot())` serves the same purpose.

## Pitfalls

- **NULL in the merge key** never matches, so those rows are inserted again on each run and appear as slow duplicate growth.
- **In dbt, `on_schema_change` defaults to `ignore`.** A column added to the model does not reach the table, with no error. Set `append_new_columns` or `fail`. Neither one fills in old rows.
- **`WHERE ts > (SELECT max(ts) FROM target)` may scan the entire source.** BigQuery cannot prune partitions on a subquery result. Fetch the value first and pass it as a literal or script variable.
- **Joined dimensions do not trigger reloads.** If the model joins `customers` and a customer changes, unchanged orders keep the old attribute. Join at read time, or widen the change detection to both tables.
- **The first run and full refresh take another code path.** Test both.

## Verify

- Open a transaction on the source, update a row, run the load, then commit. The next load must bring the row in.
- Physically delete a row and confirm it leaves the target within the documented delay.
- Run the load twice with no source change: affected rows are limited to the overlap and the checksum is constant.
- Track rows re-read per run. If the overlap returns most of the table, the column lacks an index or a job is touching every row.

## References

- [dbt incremental models](https://docs.getdbt.com/docs/build/incremental-models)
- [PostgreSQL transaction ID and snapshot functions](https://www.postgresql.org/docs/current/functions-info.html#FUNCTIONS-INFO-SNAPSHOT)
- [SQL Server MIN_ACTIVE_ROWVERSION](https://learn.microsoft.com/en-us/sql/t-sql/functions/min-active-rowversion-transact-sql)
