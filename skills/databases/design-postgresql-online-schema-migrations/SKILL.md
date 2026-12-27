---
name: design-postgresql-online-schema-migrations
description: Change PostgreSQL schemas under live traffic using lock timeouts, NOT VALID constraints, concurrent indexes and expand-contract releases. Use when an ALTER TABLE froze the application, when adding NOT NULL, a foreign key or a column type change to a large table, when a rename must survive a rolling deploy, or when "cached plan must not change result type" appears. Not for the row-copying part; see backfill-large-tables-safely.
license: MIT
metadata:
  subcategory: postgresql
  technologies: postgresql
  stage: migrate
  level: senior
  environment: any
  tools: psql, migration tool
  outputs: phased migration files, lock analysis, rollback plan
  related: backfill-large-tables-safely, resolve-lock-contention, run-mysql-online-schema-changes, test-database-code-and-migrations, plan-deployment-rollbacks
  version: '1.0'
  provenance: original
---

# Design PostgreSQL online schema migrations

End state: each step takes only a short lock or a weak one, every intermediate schema works with both the old and the new code, and an aborted step can be retried.

## Why a fast ALTER still freezes everything

`ALTER TABLE` needs `ACCESS EXCLUSIVE`. If one long `SELECT` is running, the ALTER waits, and **every later query queues behind the waiting ALTER**. The outage length equals the longest running query, not the duration of the DDL. So start every migration session with:

```sql
SET lock_timeout = '2s';
SET statement_timeout = 0;
```

On failure, back off with jitter and retry. Do not raise the timeout.

## Safe form of each change

| Change | Do this |
|---|---|
| Add column with constant default | One statement; metadata only since version 11 |
| Add column with volatile default (`gen_random_uuid()`) | Add it nullable, set the default separately, backfill. Otherwise the table is rewritten |
| NOT NULL, version 18+ | `ADD CONSTRAINT c NOT NULL col NOT VALID`, backfill, `VALIDATE CONSTRAINT c` |
| NOT NULL, versions 12-17 | `CHECK (col IS NOT NULL) NOT VALID`, validate, `SET NOT NULL` (skips the scan), drop the CHECK |
| Foreign key | `ADD ... NOT VALID`, then `VALIDATE` in a separate transaction |
| Unique constraint | `CREATE UNIQUE INDEX CONCURRENTLY`, then `ADD CONSTRAINT ... USING INDEX` |
| `varchar(50)` to `varchar(100)` or `text` | Direct; no rewrite |
| `int` to `bigint`, most other type changes | New column, sync trigger, backfill, swap names |
| Rename a column or table | Expand-contract, never in place |

## Workflow

1. For each statement, look up its lock mode in the ALTER TABLE documentation, and whether it scans or rewrites. Measure on a restored copy.
2. Put one lock-taking statement in each transaction. `NOT VALID` followed by `VALIDATE` in the same transaction holds the stronger lock for the entire scan.
3. Sequence across releases: expand the schema; deploy code that writes both shapes; backfill; validate; deploy code that reads the new shape; stop writing the old one; contract.
4. Before running, look for sessions in `pg_stat_activity` with an old `xact_start`, and pause long reports and autovacuum-heavy maintenance.
5. Drop columns last. First release code whose ORM ignores the column, because many ORMs cache the column list and still name it in INSERTs.

## Pitfalls

- **`lock_timeout` also applies to `CREATE INDEX CONCURRENTLY`** while it waits for old transactions, and a timeout leaves an invalid index. Set it to 0 for that statement only.
- **Adding a foreign key locks the referenced table too** (`SHARE ROW EXCLUSIVE`), blocking writes on, say, `users` as well as the new child.
- **"cached plan must not change result type"** hits pooled connections with prepared `SELECT *` after a column change. Select explicit columns, or let drivers re-prepare.
- **An autovacuum run to prevent wraparound does not yield** to your lock request as ordinary autovacuum does. Wait for it to finish.
- **`DROP COLUMN` frees no space** and cannot be undone. The bytes go only when rows are rewritten.
- **`ALTER TYPE ... ADD VALUE`** can run in a transaction since version 12, but the new value cannot be used until that transaction commits.
- **Partitioned tables** do not accept `CREATE INDEX CONCURRENTLY` on the parent; build per partition and attach.

## Verify

- Rehearse against a copy with a session holding `BEGIN; SELECT ...` on the table. The migration must time out cleanly while other queries keep flowing.
- Run the old release's test suite against the new schema, and the reverse, for each phase.
- `SELECT conname FROM pg_constraint WHERE NOT convalidated` returns nothing at the end.

## Rollback

Expand steps are reversed by dropping the new object. After the contract step there is no way back except restoring data, so leave at least one full release and a backup between "stop using" and "drop".

## References

- [ALTER TABLE notes and lock levels](https://www.postgresql.org/docs/current/sql-altertable.html)
- [Explicit locking and conflicts](https://www.postgresql.org/docs/current/explicit-locking.html)
- [CREATE INDEX CONCURRENTLY](https://www.postgresql.org/docs/current/sql-createindex.html#SQL-CREATEINDEX-CONCURRENTLY)
