---
name: run-mysql-online-schema-changes
description: Pick between INSTANT, INPLACE, gh-ost and pt-online-schema-change for a MySQL table change and run it without stalls or replica lag. Use when an ALTER would rebuild a large table, when threads pile up in "Waiting for table metadata lock", when replicas fall behind after DDL, or when ERROR 4092 "Maximum row versions reached" appears.
license: MIT
metadata:
  subcategory: relational
  technologies: mysql, gh-ost, percona-toolkit
  stage: migrate
  level: senior
  environment: any
  tools: mysql client, gh-ost, pt-online-schema-change
  outputs: chosen method with evidence, exact command, abort plan
  related: design-postgresql-online-schema-migrations, operate-mysql-replication-and-failover, design-innodb-indexes-and-clustering, backfill-large-tables-safely
  version: '1.0'
  provenance: original
---

# Run MySQL online schema changes

End state: the change is applied, no query waited on a metadata lock beyond a few seconds, replicas stayed within their lag budget, and there was a tested way to abort until cutover.

## Decisions

Ask the server rather than guessing. State the algorithm explicitly, so that an unsupported change fails at once instead of silently copying the table:

```sql
SET SESSION lock_wait_timeout = 5;
ALTER TABLE orders ADD COLUMN note VARCHAR(200) NULL, ALGORITHM=INSTANT;
```

| Change (8.4) | Method |
|---|---|
| Add or drop column, rename column, change default, append ENUM value | `INSTANT` |
| Add secondary index | `INPLACE, LOCK=NONE` if replicas may lag; otherwise gh-ost |
| Extend VARCHAR while its length prefix stays the same size | `INPLACE`, metadata only |
| Change type, change charset | gh-ost or pt-osc; the native path is `COPY` and blocks writes |
| Table has foreign keys | pt-osc, since gh-ost does not support them |
| Table has triggers | pt-osc with `--preserve-triggers`, or a recent gh-ost with `--include-triggers`; older gh-ost refuses |

VARCHAR lengths are counted in **bytes** for the prefix: with utf8mb4, growing past 63 characters crosses the 255-byte boundary and forces a copy.

## Workflow

1. Check size, foreign keys, triggers, row format, and `TOTAL_ROW_VERSIONS` in `INFORMATION_SCHEMA.INNODB_TABLES`. Each instant add or drop uses one version. The limit is 64 (255 from 9.1), after which a rebuild is needed.
2. Confirm free disk: the copy, its indexes, and the binary logs of the copy, on every replica.
3. Find transactions already open on the table. Any of them, even an idle one that ran a `SELECT`, blocks the metadata lock, and all later queries queue behind your ALTER.
4. Dry-run, then execute with throttling and a manual cutover:

   ```bash
   gh-ost --host="$REPLICA" --database=shop --table=orders \
     --alter="MODIFY total DECIMAL(14,4) NOT NULL" \
     --max-lag-millis=1500 --max-load=Threads_running=40 \
     --critical-load=Threads_running=200 \
     --chunk-size=1000 --cut-over-lock-timeout-seconds=3 \
     --postpone-cut-over-flag-file=/tmp/ghost.postpone --execute
   ```

   Without `--execute` it only validates.
5. Delete the flag file at a quiet time to cut over. Keep the old table for a day, then drop it off-peak.

## Pitfalls

- **`lock_wait_timeout` defaults to one year.** An ALTER that is stuck waiting blocks the table indefinitely.
- **`INPLACE` is online only on the source.** The replica applies the ALTER as one event after it completes, so a 40-minute index build becomes about 40 minutes of lag.
- **"Online" DDL fails late** when concurrent writes exceed `innodb_online_alter_log_max_size` (128 MB), or when a duplicate appears during a unique index build.
- **gh-ost needs full row images** (`binlog_row_image=FULL`) and a shared unique key without NULLs.
- **pt-osc uses triggers**, so its cost lands inside your transactions and can introduce deadlocks. gh-ost reads the binlog, but a write rate above its apply rate means that it never finishes.
- **Adding a UNIQUE key can silently drop duplicate rows**, because both tools copy with `INSERT IGNORE`. pt-osc refuses such changes unless told otherwise; with gh-ost, check for duplicates first and pass `--panic-on-warnings`.
- **A narrower type truncates** if the session's `sql_mode` is not strict.

## Verify

- Rehearse with `--test-on-replica`, which stops replication so that you can checksum both tables.
- Compare row counts and a checksum of unchanged columns across a primary key range after cutover.
- Watch `Threads_running`, metadata lock waits and lag for the duration. `SHOW CREATE TABLE` must match on every replica.

## Rollback

Before cutover, use the panic flag file or stop the process, then drop the `_gho` and `_ghc` tables. After cutover the old table lacks new writes. Recent gh-ost releases can replay them and swap back with `--revert --old-table=_orders_del`, but only if the original run used `--checkpoint` and the binlogs since cutover still exist. Decide that before starting.

## References

- [InnoDB online DDL operations](https://dev.mysql.com/doc/refman/8.4/en/innodb-online-ddl-operations.html)
- [gh-ost requirements and limitations](https://github.com/github/gh-ost/blob/master/doc/requirements-and-limitations.md)
- [pt-online-schema-change](https://docs.percona.com/percona-toolkit/pt-online-schema-change.html)
