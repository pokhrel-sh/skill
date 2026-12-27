---
name: denormalize-for-read-performance
description: Add deliberate redundancy such as copied columns, counters, summary tables or materialized views, with a declared owner and a drift check. Use when a proven slow read joins or aggregates too many rows after indexing, when COUNT(*) on a list page dominates load, or when like counts and totals have drifted from the truth. Not for cache layers outside the database; see design-cache-invalidation-strategy.
license: MIT
metadata:
  subcategory: modeling
  technologies: postgresql, mysql, sql
  stage: optimize
  level: senior
  environment: any
  tools: sql client
  outputs: redundancy decision, maintenance mechanism, reconciliation job
  related: normalize-relational-schemas, design-postgresql-indexes, diagnose-database-deadlocks, design-cache-invalidation-strategy, backfill-large-tables-safely
  version: '1.0'
  provenance: original
---

# Denormalize for read performance

End state: one named query is measurably faster, each redundant value has exactly one writer and a documented staleness bound, and a scheduled query reports drift.

## Discover

- Capture the slow query's plan and its call rate. Redundancy pays when a read touches thousands of rows to return a few, many times per second. It does not pay for a nightly report.
- Exhaust the cheaper step first: a covering index that turns the join or count into an index-only scan costs one DDL statement and cannot drift.
- Count reads against writes for the source rows. Every write now does more work inside its transaction.

## Decisions

| Need | Mechanism | Staleness |
|---|---|---|
| Avoid one join to a rarely changing attribute | Copy the column, with a composite foreign key and `ON UPDATE CASCADE` | None |
| Exact per-parent count at modest write rate | Counter updated in the same transaction | None |
| Count on a parent written by many sessions at once | Delta rows, summed by a job, or N counter slots per parent | Seconds |
| Aggregation over history | Summary table keyed by period, recomputing only open periods | Minutes |
| Complex query, moderate size, tolerance for lag | PostgreSQL materialized view | Refresh interval |

The composite-key trick is underused: give the parent `UNIQUE (id, status)`, reference both columns from the child, and the database keeps the copy correct.

## Workflow

1. Record the baseline: p95 of the target read, and p95 of every write that will maintain the copy.
2. Choose a mechanism from the table, and write the owner and staleness bound in a column comment.
3. Deploy the maintenance path first, then backfill, then switch the read. Backfilling first misses writes that land in between.
4. Make the maintenance idempotent where possible. "Set the total to the recomputed value" survives retries; "add 1" does not.
5. Schedule reconciliation for a rolling sample, plus everything changed since the last run:

   ```sql
   SELECT p.id, p.comment_count, count(c.post_id) AS actual
   FROM posts p LEFT JOIN comments c ON c.post_id = p.id
   WHERE p.updated_at > now() - interval '1 day'
   GROUP BY p.id, p.comment_count
   HAVING p.comment_count <> count(c.post_id);
   ```

6. Re-measure both sides and keep the change only if the read gain is worth the write cost.

## Pitfalls

- **Counters deadlock on InnoDB when the child is inserted first.** The foreign key check takes a shared lock on the parent row, then the counter update needs an exclusive one. Two sessions each hold S and wait for X. Update the parent before inserting the child.
- **`REFRESH MATERIALIZED VIEW` blocks readers.** `CONCURRENTLY` avoids that but needs a unique index on plain columns with no WHERE clause, and it still recomputes the entire query each time.
- **Triggers miss some paths**: MySQL does not fire triggers for foreign-key cascades, and `TRUNCATE` bypasses row triggers on both engines.
- **A frequently updated counter on a wide PostgreSQL row** copies the whole tuple per increment. Put the counter in its own narrow table so updates stay HOT.
- **Soft deletes and visibility rules** are the usual cause of drift: the counter counts rows that the page filters out.

## Verify

- Run concurrent inserts, deletes, updates that move a child between parents, and rollbacks. The reconciliation query returns nothing afterwards.
- Delete a parent with cascading children, and check any grandparent totals.
- Corrupt one value on purpose in staging and confirm that the scheduled check raises an alert.

## Rollback

Keep the normalized source authoritative and the old query behind a flag. Dropping the redundant column is safe once no reader uses it, and rebuilding it is only a backfill.

## References

- [PostgreSQL REFRESH MATERIALIZED VIEW](https://www.postgresql.org/docs/current/sql-refreshmaterializedview.html)
- [MySQL trigger syntax and cascade note](https://dev.mysql.com/doc/refman/8.4/en/create-trigger.html)
- [InnoDB locks set by SQL statements](https://dev.mysql.com/doc/refman/8.4/en/innodb-locks-set.html)
