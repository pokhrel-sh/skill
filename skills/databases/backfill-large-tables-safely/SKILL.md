---
name: backfill-large-tables-safely
description: Update or populate hundreds of millions of rows in small, resumable, throttled batches without lag, bloat or lost writes. Use when an UPDATE on a big table would run for hours, when a new column needs values for old rows, when a backfill caused replica lag or filled the disk with WAL, or when a data fix must be stoppable. Not for DAG reruns; see backfill-data-pipelines.
license: MIT
metadata:
  subcategory: operations
  technologies: postgresql, mysql
  stage: migrate
  level: senior
  environment: any
  tools: sql client, job runner
  outputs: batch job, progress table, throttle rules, completeness check
  related: design-postgresql-online-schema-migrations, run-mysql-online-schema-changes, backfill-data-pipelines, tune-postgresql-autovacuum-and-bloat, handle-replication-lag-in-applications
  version: '1.0'
  provenance: original
---

# Backfill large tables safely

End state: every old row has the correct value, rows written during the job were not overwritten, and the job could have been stopped and resumed at any moment.

## Workflow

1. **Make new writes correct first.** Deploy code or a trigger that sets the new value on every insert and update. Only then does the set of rows to fix stop growing.
2. **Dry-run the transform** as a `SELECT` over a random sample and the oldest rows. Old data contains shapes that current code never produces.
3. **Iterate by primary key range**, never by `OFFSET` or by repeatedly searching for `WHERE new_col IS NULL LIMIT n`. The second gets slower as it goes, since each batch rescans the rows already done.

   ```sql
   WITH batch AS (
     SELECT id FROM orders
     WHERE id > $1 ORDER BY id LIMIT 2000
   ), upd AS (
     UPDATE orders o
     SET region = c.region
     FROM batch b JOIN orders src ON src.id = b.id
                  JOIN customers c ON c.id = src.customer_id
     WHERE o.id = b.id AND o.region IS NULL
   )
   SELECT max(id) FROM batch;
   ```

   The `IS NULL` guard makes reruns harmless and protects values written by live traffic.
4. **Commit each batch** together with its high-water mark in a progress table. A restart then continues from the last committed key.
5. **Tune batch size by duration**: aim for 100-500 ms per batch, and adapt it as you go. Row locks last until commit, so batch time is the longest that a user request can wait.
6. **Throttle on health, not on a fixed sleep.** Before each batch, check replica lag, active sessions and disk space, and pause while any is over its limit.
7. **Run from a supervised job**, not a laptop session, with a kill switch that is read before each batch.
8. **Finish**: count remaining rows, validate the constraint, then remove the trigger.

## Decisions

| Condition | Approach |
|---|---|
| Below about a million rows, off-peak | One statement in one transaction may be fine; measure on a copy |
| More than half of a large table changes, PostgreSQL | Consider a new table filled in order and swapped, which leaves no bloat |
| Value comes from another service | Export IDs, compute offline, load into a staging table, then update from it in batches |
| Value is a pure function of the row | Generated column or an expression at read time; perhaps no backfill at all |

## Pitfalls

- **Every updated row in PostgreSQL leaves a dead one.** Updating all rows can double the table. Pace the job so that autovacuum keeps up, or run `VACUUM` between ranges, and create indexes on the new column *after* the backfill to keep updates HOT.
- **WAL and binlog volume** hits replicas, archives and CDC consumers. A logical replication slot that falls behind retains WAL on the primary's disk. Warn the owners of downstream pipelines about millions of change events.
- **Side effects of triggers and hooks**: `updated_at` changes on every row, audit tables fill up, and search indexing or webhooks fire. Decide on each before starting.
- **Reading and writing back in the application** overwrites concurrent edits. Update only the target column, with the guard.
- **Sparse keys**: a batch defined as `id BETWEEN n AND n + 2000` may be empty or full. The LIMIT form above is even.
- **Cached entities** retain the old value after the database is right.

## Verify

- Zero rows match the "still missing" predicate, checked twice with a pause between.
- Recompute the value independently for 10,000 random rows, plus the rows that changed during the run, and compare.
- Kill the job halfway in staging, restart it, and confirm that the result is identical to an uninterrupted run.

## Rollback

For a new column, stop and ignore it. When overwriting existing values, first save `(id, old_value)` per batch in a side table, because the original is otherwise recoverable only from backup.

## References

- [PostgreSQL UPDATE](https://www.postgresql.org/docs/current/sql-update.html)
- [PostgreSQL: populating a database](https://www.postgresql.org/docs/current/populate.html)
- [gh-ost throttling](https://github.com/github/gh-ost/blob/master/doc/throttle.md)
