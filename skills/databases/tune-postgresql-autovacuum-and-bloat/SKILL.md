---
name: tune-postgresql-autovacuum-and-bloat
description: Find why dead tuples or table size keep growing in PostgreSQL, unblock and tune autovacuum per table, and reclaim space online. Use when a table is far larger than its data, when "dead tuples not yet removable" appears in vacuum output, when autovacuum runs constantly or never finishes, or when transaction ID wraparound warnings show up.
license: MIT
metadata:
  subcategory: postgresql
  technologies: postgresql
  stage: operate
  level: senior
  environment: any
  tools: psql, pg_repack
  outputs: blocker diagnosis, per-table settings, space reclaim plan, alerts
  related: read-postgresql-query-plans, partition-large-postgresql-tables, resolve-lock-contention, audit-disk-usage-and-reclaim-space, design-data-retention-and-archival
  version: '1.0'
  provenance: original
---

# Tune PostgreSQL autovacuum and bloat

End state: dead tuples on hot tables stay within a bound you chose, nothing holds back cleanup unnoticed, and any one-off space reclaim happened without blocking traffic.

## Workflow

1. **Rule out a blocker before tuning anything.** Vacuum cannot remove a row that any snapshot might still need, so faster settings only repeat useless work. Run `VACUUM (VERBOSE) the_table` and look for `dead tuples not yet removable`. If the number is large, find the holder of the oldest horizon:

   ```sql
   SELECT 'session' AS src, pid::text AS id, age(backend_xmin) AS xid_age
     FROM pg_stat_activity WHERE backend_xmin IS NOT NULL
   UNION ALL
   SELECT 'slot', slot_name, greatest(age(xmin), age(catalog_xmin)) FROM pg_replication_slots
   UNION ALL
   SELECT 'prepared', gid, age(transaction) FROM pg_prepared_xacts
   ORDER BY xid_age DESC NULLS LAST;
   ```

   With `hot_standby_feedback` on, a long query on a replica shows up as the walsender's `backend_xmin` in `pg_stat_replication`.
2. **Check whether it triggers often enough.** The default threshold is 50 plus 20 percent of the table, so a 500-million-row table collects 100 million dead rows first. Version 18 caps this with `autovacuum_vacuum_max_threshold`, whose default of 100 million is still high. Set it per table:

   ```sql
   ALTER TABLE events SET (
     autovacuum_vacuum_scale_factor = 0.01,
     autovacuum_vacuum_insert_scale_factor = 0.05
   );
   ```

3. **Check whether it runs fast enough.** Set `log_autovacuum_min_duration = 0` temporarily and read elapsed time and `index scans`. More than one index scan means that dead-tuple memory filled up: raise `autovacuum_work_mem`. Version 17 replaced the old structure and lifted its 1 GB ceiling.
4. **Raise the I/O budget, not the worker count.** `autovacuum_vacuum_cost_limit` (effectively 200) is shared among all workers, so adding workers makes each one slower. Raise the limit to 1000-2000 on SSD storage, and watch read latency.
5. **Reclaim space only if it will not be reused.** Bloat that refills next week is not worth a rewrite.

## Reclaiming space

| Option | Lock | Notes |
|---|---|---|
| `REINDEX INDEX CONCURRENTLY` (12+) | Weak | Try first; indexes are often most of the bloat |
| `REPACK (CONCURRENTLY)` (19+) | Weak, brief exclusive at the swap | Needs a primary key or replica-identity index, and a replication slot |
| `pg_repack` extension | Same pattern, trigger based | For versions before 19; the client and extension versions must match |
| `VACUUM FULL` | Exclusive throughout | Maintenance windows only |

Each rewrite needs free disk of roughly the table plus its indexes, plus WAL for the replicas.

## Pitfalls

- **Ordinary `VACUUM` rarely returns space to the operating system**, only empty pages at the end of the file. That truncation takes an exclusive lock which is replayed on standbys and cancels queries there. `vacuum_truncate = off` avoids it.
- **"canceling autovacuum task"** repeating for one table means that frequent DDL or explicit locks starve it. Anti-wraparound runs do not give way and then block the DDL instead.
- **An abandoned replication slot** retains both WAL and catalog rows. The disk usually fills before anybody notices the bloat.
- **`n_dead_tup` is an estimate**, and is reset by a crash or `pg_stat_reset`. Confirm with `pgstattuple_approx` before acting.
- **Turning autovacuum off for a bulk load** and forgetting to restore it is a classic route to forced freezing during peak hours.

## Verify

- Graph dead tuples per hot table: a sawtooth with a stable ceiling. A rising floor means a blocker is back.
- Alert on `max(age(datfrozenxid))` well above `autovacuum_freeze_max_age` (200 million by default), on `xact_start` older than an hour, and on slot age.
- Compare `pg_total_relation_size` and the index-only scan `Heap Fetches` before and after.

## References

- [Routine vacuuming](https://www.postgresql.org/docs/current/routine-vacuuming.html)
- [Vacuum configuration](https://www.postgresql.org/docs/current/runtime-config-vacuum.html)
- [REPACK](https://www.postgresql.org/docs/19/sql-repack.html)
- [pg_repack](https://reorg.github.io/pg_repack/)
