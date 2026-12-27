---
name: recover-corrupted-application-state
description: Contain, scope and repair wrong or damaged application data without destroying evidence, then stop the writer that caused it. Use when records contradict each other, a bad deploy or script wrote wrong values, caches or search indexes disagree with the database, or "database disk image is malformed" appears. Not for full point-in-time restores; see recover-postgresql-point-in-time.
license: MIT
metadata:
  subcategory: debugging
  technologies: postgresql, sqlite, any
  stage: operate
  level: senior
  environment: production
  tools: sql client, sqlite3, pg_amcheck
  outputs: affected-record list, reviewed repair script, before-image table, invariant monitor
  related: recover-postgresql-point-in-time, model-state-machines-explicitly, backfill-large-tables-safely, recover-from-failed-deployment, write-blameless-postmortems
  version: '1.0'
  provenance: original
---

# Recover corrupted application state

End state: no new damage, a full list of affected records, repaired values that satisfy the invariants, and before-images that can undo the repair.

## Workflow

1. **Stop the bleeding, not the system.** Disable the writer through a flag, paused consumer or revoked permission. Pause expiry jobs, log rotation and backup pruning at once: the last clean backup may be deleted tonight.
2. **Snapshot before touching anything.** Copy affected tables or files as they are. Repairs often reveal that the first theory was wrong.
3. **Decide which kind it is**, because the paths have nothing in common:

   | Kind | Signs | Path |
   |---|---|---|
   | Logical | Valid rows, wrong values | Steps 4 to 8 |
   | Derived | Cache, index or read model disagrees with source | Rebuild from the source; never hand-edit |
   | Physical | Checksum errors, malformed page, crash on read | Restore from backup or replica; salvage only what is missing |

4. **Write the invariant as a query** returning violators, such as ledger sum versus stored balance. Its first and last timestamps date the incident.
5. **Find the last correct source**: event log, audit table, change stream, a backup restored elsewhere, provider statements, request logs. Rank them, since they will disagree.
6. **Compute corrections in a separate table** with id, current value, new value, source and reason. Have someone review it by sampling and by totals.
7. **Apply guarded, in batches**, touching only rows still in the state that you analysed:

   ```sql
   BEGIN;
   INSERT INTO repair_undo SELECT a.id, a.balance, now() FROM accounts a JOIN repair r USING (id);
   UPDATE accounts a SET balance = r.new_balance
   FROM repair r
   WHERE a.id = r.id AND a.balance = r.old_balance;
   COMMIT;
   ```

   Rows that did not match changed in the meantime and need a fresh calculation.
8. **Propagate**: invalidate caches, reindex, tell downstream consumers and warehouses, and correct what customers were already told or charged.

## Physical damage

- PostgreSQL: run `pg_amcheck --heapallindexed` on a copy. An index that fails can be rebuilt with `REINDEX`; a damaged heap cannot. A glibc upgrade can break text index ordering with no disk fault at all, which shows as "missing" rows or duplicate keys.
- SQLite: copy `app.db`, `app.db-wal` and `app.db-journal` together. Deleting the WAL discards committed transactions. Then `sqlite3 app.db .recover > data.sql` and load it into a new file; use `PRAGMA integrity_check` on the result.
- `zero_damaged_pages` discards data. It is a last resort on a copy.

## Pitfalls

- **Restoring everything** to fix 200 rows discards days of valid writes. Restore beside production and copy the rows over.
- **Repair through the application** fires emails, webhooks and `updated_at`. Direct SQL skips validation. Choose knowingly and list what each skips.
- **Fixing data before code.** The next request corrupts it again, and the repaired rows can no longer be distinguished.
- **Replaying events that contain the bug's output** reproduces the damage. Filter by producer version.
- **Balances corrected by overwrite** leave no trail. In ledgers, post a compensating entry.

## Verify

- The invariant query returns zero rows, and still does a day later.
- Totals before and after differ by exactly the sum of approved corrections.
- Restore the undo table for ten rows in staging to prove that reversal works.
- The query runs on a schedule with an alert from now on.

## References

- [SQLite: how to corrupt a database file](https://www.sqlite.org/howtocorrupt.html)
- [SQLite recovery](https://www.sqlite.org/recovery.html)
- [pg_amcheck](https://www.postgresql.org/docs/current/app-pgamcheck.html)
