---
name: choose-transaction-isolation-levels
description: Pick the isolation level or explicit lock that prevents a specific concurrency anomaly, and handle the retries it demands. Use when balances or stock go wrong under concurrent requests, when "could not serialize access due to concurrent update" or SQLSTATE 40001 appears, when a read-then-write check is bypassed, or when porting between PostgreSQL, MySQL, Oracle and SQL Server.
license: MIT
metadata:
  subcategory: concurrency
  technologies: postgresql, mysql, sql server
  stage: design
  level: senior
  environment: any
  tools: two sql sessions
  outputs: anomaly list, isolation or locking choice, retry wrapper, concurrency test
  related: diagnose-database-deadlocks, resolve-lock-contention, prevent-inventory-overselling, implement-idempotency-keys
  version: '1.0'
  provenance: original
---

# Choose transaction isolation levels

End state: each invariant is protected by a named mechanism, every transaction that can fail with a serialization error is retried as a whole, and a two-session test proves it.

## Same name, different behaviour

| Level | PostgreSQL | MySQL InnoDB |
|---|---|---|
| Default | READ COMMITTED | REPEATABLE READ |
| REPEATABLE READ, lost update | Prevented; the second writer gets 40001 | **Not prevented**: plain reads use the snapshot, while the UPDATE sees the latest row |
| REPEATABLE READ, write skew | Possible | Possible |
| SERIALIZABLE | Optimistic (SSI), aborts with 40001 | Plain SELECTs become shared locks, so expect deadlocks |

Oracle's SERIALIZABLE is snapshot isolation and permits write skew. SQL Server's READ COMMITTED blocks readers unless `READ_COMMITTED_SNAPSHOT` is on, as it is by default in Azure SQL Database.

## Workflow

1. **Write the invariant as a sentence** and list the rows that it reads. "Balance never below zero" reads one row. "At least one doctor on call" reads a set.
2. **Choose the weakest sufficient mechanism:**

   | Invariant | Mechanism at READ COMMITTED |
   |---|---|
   | One row, expressible in SQL | Atomic conditional update; check the affected row count |
   | One row, logic in the application | `SELECT ... FOR UPDATE`, or a version column compared in the WHERE clause |
   | Uniqueness or no overlap | Unique or exclusion constraint |
   | Rule across a set of rows | Lock a parent row that represents the set, or use SERIALIZABLE |

   ```sql
   UPDATE accounts SET balance = balance - 50
   WHERE id = $1 AND balance >= 50;
   ```

3. **For SERIALIZABLE, enrol every participant.** PostgreSQL only detects conflicts between serializable transactions. One READ COMMITTED writer on the same tables breaks the guarantee without any error.
4. **Retry the whole transaction**, including the reads and the decisions, on SQLSTATE 40001 and 40P01, with jittered backoff and a cap. Repeating just the failed statement is impossible, since the transaction is already aborted.
5. **Keep side effects out** of the retried block: emails and HTTP calls would run again.

## Pitfalls

- **The conditional check can be stale inside READ COMMITTED.** `SELECT` followed by `UPDATE ... SET balance = :computed` loses an update even though both run in one transaction. Being "in a transaction" gives atomicity, not isolation from this.
- **An UPDATE under READ COMMITTED re-evaluates its WHERE only for the row it waited on.** Subqueries in the same statement keep the old snapshot, so `WHERE (SELECT count(*) ...) < 10` is not a safe guard.
- **Small tables cause false conflicts under SSI.** A sequential scan takes a predicate lock on the entire relation. Make sure the reads use an index before you conclude that contention is too high.
- **`FOR UPDATE` cannot lock rows that do not exist.** Two sessions checking "no booking yet" both proceed on PostgreSQL. InnoDB takes gap locks, which then deadlock when both insert.
- **Errors can surface at COMMIT.** A wrapper that catches exceptions only around statements misses them.
- **ORM defaults differ**: some issue `SET TRANSACTION` after the first query, which PostgreSQL rejects, and some pools retain a session-level change.
- **SERIALIZABLE is refused on a PostgreSQL hot standby.** Use the primary, or REPEATABLE READ with its limits understood.

## Verify

- Write a deterministic test with two connections and explicit interleaving: both read, both write, both commit. It must fail before the fix and pass afterwards.
- Run a stress test with a total invariant, such as constant sum of balances across random transfers, and check it from a separate session.
- Track the retry rate. A sustained rate above a few percent means the transactions are too long or the reads too broad.

## References

- [PostgreSQL transaction isolation](https://www.postgresql.org/docs/current/transaction-iso.html)
- [InnoDB isolation levels](https://dev.mysql.com/doc/refman/8.4/en/innodb-transaction-isolation-levels.html)
- [A Critique of ANSI SQL Isolation Levels](https://www.microsoft.com/en-us/research/publication/a-critique-of-ansi-sql-isolation-levels/)
