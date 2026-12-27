---
name: diagnose-database-deadlocks
description: Reconstruct a PostgreSQL or MySQL deadlock from its log, find the inconsistent lock order, and remove the cycle. Use when "deadlock detected" (40P01) or "Deadlock found when trying to get lock" (1213) appears, when concurrent upserts or batch updates abort each other, or when InnoDB gap locks deadlock on inserts. Not for sessions that wait without a cycle; see resolve-lock-contention.
license: MIT
metadata:
  subcategory: concurrency
  technologies: postgresql, mysql
  stage: debug
  level: senior
  environment: any
  tools: database logs, sql client
  outputs: lock timeline, code change, retry handling, regression test
  related: resolve-lock-contention, choose-transaction-isolation-levels, design-innodb-indexes-and-clustering, debug-deadlocks-in-native-code
  version: '1.0'
  provenance: original
---

# Diagnose database deadlocks

End state: a written timeline of which transaction took which lock in what order, a change that makes the order consistent, and a test that reproduced the cycle beforehand.

## Collect

- **PostgreSQL** logs both processes, their lock modes and current statements after `deadlock_timeout` (1 second). The context line gives the tuple, such as `while updating tuple (12,7) in relation "orders"`; read it with `SELECT * FROM orders WHERE ctid = '(12,7)'` soon, before the row moves.
- **MySQL** keeps only the most recent one in `SHOW ENGINE INNODB STATUS`. Set `innodb_print_all_deadlocks = ON` to send all of them to the error log.

Both reports show the statement that was *waiting*, not the earlier statement that took the lock being waited on. The other half of the cycle is in your application code. Find it by searching the transaction that issues the logged statement and listing everything it ran before.

## Workflow

1. Draw the timeline with two columns, one row per lock, including locks taken implicitly by foreign keys, unique checks and triggers.
2. Classify it:

   | Pattern | Fix |
   |---|---|
   | Same rows in different order (batches, `IN` lists) | Sort by primary key before locking |
   | Two tables in opposite order in two code paths | Agree on one order; touch the parent first |
   | Shared lock upgraded to exclusive | Take the exclusive lock at the start |
   | Gap lock against insert (InnoDB) | READ COMMITTED, or upsert directly instead of checking first |
   | Scan locks unrelated rows (InnoDB) | Index the WHERE columns |

3. For multi-row updates, lock in order explicitly, because `UPDATE ... WHERE id IN (...)` locks in plan order:

   ```sql
   WITH locked AS (
     SELECT id FROM stock WHERE id = ANY($1) ORDER BY id FOR UPDATE
   )
   UPDATE stock s SET reserved = reserved + 1
   FROM locked WHERE s.id = locked.id;
   ```

4. Sort the rows of multi-row `INSERT ... ON CONFLICT` or `ON DUPLICATE KEY UPDATE` in the application as well.
5. Add a bounded retry of the full transaction regardless. Some cycles are not worth eliminating, but the retry must not be the only response to a frequent one.

## Pitfalls

- **1213 and 1205 leave different states in MySQL.** A deadlock rolls back the whole transaction. A lock wait timeout rolls back only the statement by default (`innodb_rollback_on_timeout = OFF`), so code that catches 1205 and continues may commit half of its work.
- **`SELECT ... FOR UPDATE` on a missing row** takes a gap lock under REPEATABLE READ. Two sessions can both hold it, and each then blocks the other's insert.
- **A duplicate-key failure takes a shared lock** on the existing InnoDB record. With three sessions inserting the same key, a rollback of the first can leave the other two deadlocked.
- **`FOR UPDATE` on a parent blocks foreign key checks** in PostgreSQL. If you do not change the key, `FOR NO KEY UPDATE` avoids conflict with concurrent child inserts.
- **Lowering `deadlock_timeout`** finds cycles sooner but makes every ordinary lock wait run the detector. It fixes nothing.
- **ORM flush order** follows its unit-of-work rules rather than your code. Log the emitted SQL before you reason about order.
- **Autovacuum named in a report** is seldom the cause. Look at the manual lock or DDL beside it.

## Verify

- Reproduce with two sessions and explicit pauses that follow the timeline. The original order deadlocks, and the new one waits and completes.
- Run a load test with keys drawn from a small hot set. Compare `pg_stat_database.deadlocks`, or the count from the MySQL error log, before and after.
- Force a deadlock in staging and confirm that the retry repeats the whole unit of work exactly once.

## References

- [PostgreSQL deadlocks](https://www.postgresql.org/docs/current/explicit-locking.html#LOCKING-DEADLOCKS)
- [Deadlocks in InnoDB](https://dev.mysql.com/doc/refman/8.4/en/innodb-deadlocks.html)
- [Locks set by different SQL statements](https://dev.mysql.com/doc/refman/8.4/en/innodb-locks-set.html)
