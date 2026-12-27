---
name: resolve-lock-contention
description: Trace blocked sessions to the root blocker in PostgreSQL or MySQL, relieve an incident safely, and redesign hot rows or long transactions. Use when queries hang with low CPU, when many sessions wait on "Lock transactionid" or "Waiting for table metadata lock", when "Lock wait timeout exceeded" appears, or when one counter row limits throughput. Not for cycles reported as deadlocks; see diagnose-database-deadlocks.
license: MIT
metadata:
  subcategory: concurrency
  technologies: postgresql, mysql
  stage: debug
  level: senior
  environment: any
  tools: sql client
  outputs: blocker tree, incident action, redesigned transaction, wait alerts
  related: diagnose-database-deadlocks, diagnose-slow-database-in-production, choose-transaction-isolation-levels, reduce-lock-contention-in-applications, design-postgresql-online-schema-migrations
  version: '1.0'
  provenance: original
---

# Resolve database lock contention

End state: the session at the root of the wait tree is known, service is restored with the least destructive action, and the pattern that made it possible is changed.

## Workflow

1. **Find the root, not a victim.** In PostgreSQL:

   ```sql
   SELECT a.pid, pg_blocking_pids(a.pid) AS blocked_by, a.state,
          now() - a.xact_start AS xact_age, a.wait_event_type, a.wait_event,
          left(a.query, 80) AS query
   FROM pg_stat_activity a
   WHERE cardinality(pg_blocking_pids(a.pid)) > 0
      OR a.pid IN (SELECT unnest(pg_blocking_pids(pid)) FROM pg_stat_activity)
   ORDER BY xact_age DESC NULLS LAST;
   ```

   The root has an empty `blocked_by`. In MySQL, use `sys.innodb_lock_waits` for rows and `sys.schema_table_lock_waits` for metadata locks.
2. **Read its state.** `idle in transaction` means that the application holds the lock while doing something else, and the `query` shown is only its *last* statement, not the one that took the lock. `active` means a slow statement.
3. **Save the evidence** (the query output, `client_addr`, `application_name`) before touching anything.
4. **Act from mild to severe**: `pg_cancel_backend(pid)` stops a running statement but does nothing to an idle transaction, which needs `pg_terminate_backend(pid)`. Estimate rollback cost first: on InnoDB, undoing a large write can take longer than the write did and keeps its locks throughout.
5. **Remove the cause** using the table below, then add timeouts so that a repeat fails small.

## Decisions

| Cause | Redesign |
|---|---|
| External call inside a transaction | Move it outside; commit a pending state first |
| Hot counter or balance row | Update it last in the transaction, or use N slots summed on read, or append deltas |
| Workers competing for the same job rows | `FOR UPDATE SKIP LOCKED LIMIT n` |
| DDL queued behind a long read | `lock_timeout` on DDL plus retry |
| Batch job locking thousands of rows | Smaller batches, committed individually |
| InnoDB locking rows outside the filter | Index the filter, or use READ COMMITTED |

Statement order matters more than it seems: the row lock lasts from the update until commit, so moving the contended update from first to last shortens the hold time without changing the logic.

## Guard rails

```sql
ALTER ROLE app SET idle_in_transaction_session_timeout = '30s';
ALTER ROLE app SET lock_timeout = '5s';
```

PostgreSQL 17 adds `transaction_timeout`. In MySQL, `innodb_lock_wait_timeout` (50 seconds) is usually too long for a web request.

## Pitfalls

- **A waiting exclusive lock blocks new readers.** An innocent `ALTER` waiting on a report makes the whole table look locked. The root is the report, but cancelling the ALTER restores service faster.
- **Killing a victim changes nothing**, as its retry joins the end of the same queue.
- **`LWLock` waits are not row locks.** `pg_blocking_pids` returns nothing for them. `LockManager` points to too many partitions or indexes per query; `WALWrite` and `WALSync` point to commit rate.
- **Prepared transactions** hold locks with no session, survive a restart, and appear only in `pg_prepared_xacts`.
- **`SKIP LOCKED` gives an inconsistent view** by design. Use it for queues and not for reports or balances.
- **`log_lock_waits` was off by default before version 19**, so older servers leave no trace unless you enabled it.

## Verify

- Replay the pattern with concurrent clients and measure throughput for the hot row before and after.
- Hold a transaction open deliberately and confirm that the timeout ends it and that the application recovers its connection.
- Alert when any session has been blocked for more than 10 seconds, and when a transaction has been idle for longer than the timeout.

## References

- [PostgreSQL pg_locks and pg_blocking_pids](https://www.postgresql.org/docs/current/view-pg-locks.html)
- [PostgreSQL client timeouts](https://www.postgresql.org/docs/current/runtime-config-client.html)
- [MySQL innodb_lock_waits view](https://dev.mysql.com/doc/refman/8.4/en/sys-innodb-lock-waits.html)
