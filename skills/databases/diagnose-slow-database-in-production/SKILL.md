---
name: diagnose-slow-database-in-production
description: Triage a slow or overloaded PostgreSQL or MySQL server in minutes by separating saturation, waiting, plan change and workload growth, then stabilise it. Use when all queries got slow at once, when database CPU sits at 100 percent, when latency jumped with no deploy, when connections pile up, or when someone suggests restarting the database. Not for reading one plan; see read-postgresql-query-plans.
license: MIT
metadata:
  subcategory: operations
  technologies: postgresql, mysql
  stage: debug
  level: senior
  environment: any
  tools: pg_stat_activity, pg_stat_statements, performance schema, iostat
  outputs: evidence snapshot, classified cause, mitigation, follow-up fixes
  related: read-postgresql-query-plans, resolve-lock-contention, pool-postgresql-connections-with-pgbouncer, diagnose-disk-io-bottlenecks, forecast-service-capacity
  version: '1.0'
  provenance: original
---

# Diagnose a slow database in production

End state: the cause is classified from evidence within about ten minutes, a reversible mitigation is in place, and the data needed for a permanent fix has been saved.

## Workflow

1. **Save a snapshot before changing anything.** Restarting destroys the evidence, empties the cache, and often makes the following half hour worse.

   ```sql
   SELECT now(), state, wait_event_type, wait_event, count(*),
          max(now() - query_start) AS longest
   FROM pg_stat_activity
   WHERE backend_type = 'client backend'
   GROUP BY 2, 3, 4 ORDER BY 5 DESC;
   ```

   Run it several times a few seconds apart. For MySQL, use `sys.session` and `SHOW ENGINE INNODB STATUS`.
2. **Classify by what the active sessions are doing:**

   | Picture | Class | Next |
   |---|---|---|
   | Active, no wait event, count above CPU cores | CPU saturation | Step 3 |
   | `IO` / `DataFileRead` dominant | Reads missing the cache | Step 3, then storage limits |
   | `Lock` dominant, CPU low | Blocking | Find the root blocker |
   | `LWLock` such as `LockManager`, or commit waits (`WALSync`) | Internal contention or slow commits | Partitions touched per query, commit rate, disk latency |
   | `Client` / `ClientRead` in open transactions | The application is slow, not the database | Application profile |
   | Few sessions at the server, clients queueing | Pool exhaustion | Pool wait time |

3. **Find what changed in the workload.** Take two copies of `pg_stat_statements` 60 seconds apart and rank by the difference in `total_exec_time` and in `calls`. Cumulative totals mainly show last month. MySQL: `performance_schema.events_statements_summary_by_digest`.
   - More calls at the same mean: traffic, a retry storm, or a cache that stopped working.
   - Same calls at a higher mean: plan change, data growth, bloat or cold cache.
4. **Correlate with time**: autovacuum and `ANALYZE` times in `pg_stat_user_tables`, checkpoints, backups, cron jobs, feature flags, and a threshold crossed by a large customer.
5. **Mitigate with the smallest reversible action**: cancel the runaway statement, turn off the feature or job, shed load at the application, run `ANALYZE` on the table with the bad estimate, or add the missing index `CONCURRENTLY`.
6. **Confirm** that the active session count has fallen, then schedule the permanent fix.

## Pitfalls

- **More connections make saturation worse.** With all cores busy, raising the pool size or adding application instances only lengthens the queue. Reducing concurrency frequently restores throughput.
- **Retries amplify.** Clients time out after 5 seconds and retry while the server continues the first attempt. Set `statement_timeout` just below the client's limit.
- **Cloud volumes run out of burst credit.** Latency climbs suddenly at constant IOPS. Compare achieved IOPS and throughput with the limits of both the volume **and** the instance type.
- **A plan can flip with no deploy.** Fresh statistics, or a date moving beyond the histogram's upper end, make the planner expect one row. `min_exec_time` against `max_exec_time` reveals two populations.
- **The slowest query is seldom the main load.** One taking 2 ms and running 20,000 times a second uses 40 cores' worth of time.
- **A long-open transaction hurts from a distance.** In MySQL, a rising "History list length" slows consistent reads across all tables; in PostgreSQL it leaves dead rows for every index scan to skip.
- **`pg_stat_statements` evicts entries** above `pg_stat_statements.max` (5,000). Queries with varying IN-list lengths or literal table names push out useful ones.

## Verify

- Active sessions are below the core count, and p95 at the application is back at its usual level for the same hour last week.
- Undo the mitigation in a controlled way after the fix. If the problem returns, the diagnosis was incomplete.
- Schedule regular snapshots of these views, so that the next incident has a baseline to compare with.

## References

- [PostgreSQL wait events](https://www.postgresql.org/docs/current/monitoring-stats.html#WAIT-EVENT-TABLE)
- [pg_stat_statements](https://www.postgresql.org/docs/current/pgstatstatements.html)
- [MySQL statement digests](https://dev.mysql.com/doc/refman/8.4/en/performance-schema-statement-digests.html)
