---
name: partition-large-postgresql-tables
description: Partition a large PostgreSQL table by range, list or hash, convert an existing table with minimal locking, and automate partition creation and removal. Use when deletes of old data cause bloat, when a time-based table passes hundreds of gigabytes, when "no partition of relation found for row" appears, or when queries touch every partition.
license: MIT
metadata:
  subcategory: postgresql
  technologies: postgresql, pg_partman
  stage: implement
  level: senior
  environment: any
  tools: psql, pg_partman
  outputs: partitioned table ddl, conversion plan, maintenance job
  related: design-data-retention-and-archival, tune-postgresql-autovacuum-and-bloat, store-time-series-with-timescaledb, shard-relational-databases, backfill-large-tables-safely
  version: '1.0'
  provenance: original
---

# Partition large PostgreSQL tables

End state: old data leaves by dropping a partition instead of `DELETE`, hot queries prune to a few partitions, and next month's partition exists before it is needed.

## Decisions

Partition for **data lifecycle or maintenance size**. It is seldom a way to speed up a query that already has a good index; a lookup that lacks the partition key gets slower, as it probes every partition's index.

- **Range on time**: retention and append-heavy data. Choose the interval so that the newest partition and its indexes fit in memory, and dropping one matches the retention unit.
- **List**: a few stable values with separate lifecycles.
- **Hash**: spreading vacuum and index work when no natural range exists. Growing the count means moving rows, so choose generously.
- **Total count**: tens to a few hundred is comfortable. Thousands work only when queries reliably prune, because planning time and per-session memory grow.

**The blocking question**: every `PRIMARY KEY` and `UNIQUE` constraint must include the partition key. If `id` alone must stay unique, enforce it elsewhere or generate it as a UUID, and list the foreign keys that point at the table before starting.

## Workflow

To convert an existing table:

1. Make the key column NOT NULL and add a CHECK that states the exact bounds used in step 4, `NOT VALID`, then validate it. Without a proof, the attach scans the table under an exclusive lock.
2. Create the new partitioned parent with `LIKE old INCLUDING DEFAULTS`, plus partitions for the future.
3. Build a unique index matching the new primary key on the old table with `CONCURRENTLY`.
4. In one short transaction with `lock_timeout` set: drop the old primary key, run `ADD PRIMARY KEY USING INDEX` with the new index, swap the names, and attach the old table as a single large partition. A bare unique index is not matched to the parent's key, and the attach would then build another one while holding its lock.

   ```sql
   ALTER TABLE events ATTACH PARTITION events_legacy
     FOR VALUES FROM (MINVALUE) TO ('2027-01-01');
   ```

5. Leave the legacy partition to age out, or split it later in batches. Do not move rows up front.
6. Transfer what the rename leaves behind: sequence ownership, grants, triggers, publications, row security policies and inbound foreign keys.

## Maintain

- Create partitions several intervals ahead, using pg_partman or a scheduled job, and **alert when fewer than two future ones exist**.
- Remove with `DETACH PARTITION ... CONCURRENTLY` followed by `DROP TABLE`. It cannot run in a transaction and is refused when a default partition exists. If interrupted, finish with `FINALIZE`.
- Add an index with `CREATE INDEX ... ON ONLY parent`, build each child `CONCURRENTLY`, then `ALTER INDEX ... ATTACH PARTITION`. The parent index stays invalid until the last child is attached.

## Pitfalls

- **A default partition is a trap at scale.** It hides missing partitions, and each later attach scans it under an exclusive lock. Prefer an error and an alert.
- **Autovacuum never analyzes the parent**, only the leaves. Schedule `ANALYZE parent`, or join estimates across partitions go stale.
- **Pruning needs the key in a usable form.** `date_trunc('month', created_at) = ...` prunes nothing. A key arriving through a join prunes only at run time, which shows as `never executed` nodes.
- **Many partitions times many indexes** exhaust the fast-path lock slots, and `LWLock:LockManager` waits appear under concurrency. Version 18 scales the slots with `max_locks_per_transaction`.
- **Updating the partition key moves the row**, and a concurrent update of that row can fail with a serialization error.
- **Timezone drift**: bounds on a `timestamptz` key use the session's zone when written as bare dates. Create them all in UTC.

## Verify

- `EXPLAIN` on the ten hottest queries lists only the partitions expected. Count the ones that hit all of them.
- Rehearse create, attach, detach and drop on a restored copy while a write load runs, and record the longest blocked statement.
- Insert a row dated beyond the last partition in staging and confirm that monitoring fired before the insert would have failed.

## Rollback

Until rows land in the new partitions, detach the legacy table and rename it back. Afterwards, copy the new rows into it first.

## References

- [Table partitioning](https://www.postgresql.org/docs/current/ddl-partitioning.html)
- [pg_partman](https://github.com/pgpartman/pg_partman)
