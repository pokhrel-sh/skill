---
name: handle-replication-lag-in-applications
description: Route reads to replicas without showing users stale or vanishing data, using position tokens, sticky reads and lag-aware fallbacks. Use when a record is missing right after it was saved, when a page flickers between old and new values, when "canceling statement due to conflict with recovery" appears, or when adding read replicas to an existing application.
license: MIT
metadata:
  subcategory: operations
  technologies: postgresql, mysql
  stage: implement
  level: senior
  environment: backend service
  tools: sql client
  outputs: read routing policy, consistency token code, lag metrics, staleness tests
  related: operate-mysql-replication-and-failover, fail-over-database-replicas, design-cache-invalidation-strategy, choose-transaction-isolation-levels
  version: '1.0'
  provenance: original
---

# Handle replication lag in applications

End state: each read has a declared staleness tolerance, users always see their own writes, and a lagging replica costs capacity rather than correctness.

## Workflow

1. **Classify every read** before moving any:

   | Read | Destination |
   |---|---|
   | Decides a write (balance check, uniqueness, permission) | Primary, always |
   | User looks at what they just changed | Replica with a position check, or the primary |
   | Other people's content, search, listings | Replica within a lag limit |
   | Reports | Dedicated replica |

2. **Start with stickiness.** After a write, send that user's reads to the primary for a few seconds through a timestamp in the session. It is simple, and sufficient if lag is usually below the window. Per-process memory does not work once a second instance serves the next request.
3. **Use a position token for a guarantee.** Capture it after commit, and wait for it on the replica:

   ```sql
   -- PostgreSQL, primary, after COMMIT
   SELECT pg_current_wal_insert_lsn();
   -- PostgreSQL 19+, replica, as the first statement
   WAIT FOR LSN '0/306EE20' WITH (TIMEOUT '200ms', NO_THROW);
   -- MySQL replica: 0 = caught up, 1 = timed out
   SELECT WAIT_FOR_EXECUTED_GTID_SET('GTID_SET', 1);
   ```

   On PostgreSQL 18 and earlier, poll `pg_last_wal_replay_lsn() >= $token`. MySQL returns the write's own GTID to the client with `session_track_gtids = OWN_GTID`.
4. **On timeout, fall back to the primary** with a limit on how many requests may do so. Otherwise one slow replica moves the entire read load to the primary at its worst moment.
5. **Remove lagging replicas from rotation** by a measured heartbeat age, with hysteresis, and keep at least one in service.
6. **Pin each session to one replica** so that time never moves backwards between two pages.

## Measure lag correctly

Write a heartbeat row on the primary every second, and subtract on the replica. `now() - pg_last_xact_replay_timestamp()` keeps rising on an idle primary although nothing is behind, which causes false alarms at night. Byte lag from `pg_stat_replication` misses the cause when replay is blocked by a query.

## Pitfalls

- **A cache filled from a replica makes staleness last.** The write invalidates the key, a reader reloads the old row from the replica, and the stale value stays for the whole TTL. Fill from the primary after invalidation, or store the version and refuse older ones.
- **Queue consumers outrun replication.** A worker that receives "order created" and reads a replica finds nothing. Send the token in the message or read the primary.
- **ORM routers split by verb.** `SELECT ... FOR UPDATE` and SELECT statements calling functions that write must go to the primary, as must every statement within an open write transaction.
- **Long replica queries are cancelled** after `max_standby_streaming_delay` (30 seconds) when vacuum has removed rows that they need. `hot_standby_feedback = on` avoids most of this by letting bloat grow on the primary. For reports, use a separate replica with a longer delay.
- **`synchronous_commit = on` with a synchronous standby does not imply visibility** there. Only `remote_apply` does, and each commit then waits for replay.
- **Lag comes in bursts**: bulk updates, DDL and vacuum of large tables. A mean of 20 ms says nothing about these.

## Verify

- Delay a staging replica on purpose with `recovery_min_apply_delay = '5s'` (MySQL: `SOURCE_DELAY`), and run the end-to-end suite. Any test that fails has a misrouted read.
- Assert monotonic reads: poll one record during updates, and check that its version never decreases.
- Stop replay completely and confirm that traffic moves within the fallback limit and an alert fires.

## References

- [PostgreSQL WAIT FOR](https://www.postgresql.org/docs/19/sql-wait.html)
- [PostgreSQL hot standby query conflicts](https://www.postgresql.org/docs/current/hot-standby.html#HOT-STANDBY-CONFLICT)
- [MySQL GTID functions](https://dev.mysql.com/doc/refman/8.4/en/gtid-functions.html)
