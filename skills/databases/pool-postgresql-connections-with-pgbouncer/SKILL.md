---
name: pool-postgresql-connections-with-pgbouncer
description: Size and configure PgBouncer in front of PostgreSQL, choose a pooling mode, and fix the session features that transaction pooling breaks. Use when "too many clients already" or "remaining connection slots are reserved" appears, when serverless or autoscaled apps exhaust connections, when queries wait although the database is idle, or when 'prepared statement "S_1" already exists' shows up.
license: MIT
metadata:
  subcategory: postgresql
  technologies: postgresql, pgbouncer
  stage: operate
  level: mid
  environment: linux
  tools: pgbouncer, psql
  outputs: pgbouncer.ini, pool size calculation, compatibility fixes, alerts
  related: diagnose-slow-database-in-production, implement-postgresql-row-level-security, fail-over-database-replicas, resolve-lock-contention
  version: '1.0'
  provenance: original
---

# Pool PostgreSQL connections with PgBouncer

End state: thousands of client connections share a few dozen server connections, queueing is visible and bounded, and no code relies on session state that pooling discards.

## Discover

- Count where connections come from: `SELECT application_name, state, count(*) FROM pg_stat_activity GROUP BY 1, 2`. Mostly `idle` means that pooling helps. Mostly `active` or `idle in transaction` means it will only move the queue.
- Search the code for session features (listed below) before choosing a mode.

## Workflow

1. **Size from the database outward.** Start with active server connections at about 2-4 times the CPU cores in total, then tune by measuring throughput. `default_pool_size` (20) applies **per user and database pair, per PgBouncer process**. Four users, three PgBouncer hosts and a size of 20 allow 240 server connections.
2. **Cap it properly** with `max_db_connections`, and keep the sum across processes below `max_connections` minus superuser and maintenance slots.
3. **Use transaction mode** for web workloads:

   ```ini
   [databases]
   app = host=10.0.0.5 port=5432 dbname=app

   [pgbouncer]
   pool_mode = transaction
   max_client_conn = 5000
   default_pool_size = 25
   max_db_connections = 60
   max_prepared_statements = 200
   query_wait_timeout = 15
   server_idle_timeout = 300
   ```

   `query_wait_timeout` defaults to 120 seconds, which is far beyond most HTTP timeouts, so clients give up while their queries remain queued.
4. **Raise the file descriptor limit** (`LimitNOFILE`) above `max_client_conn` plus server connections.
5. **Shrink application pools.** With PgBouncer present, a large in-process pool only holds client slots.
6. **Send migrations, `pg_dump` and `LISTEN` consumers directly to PostgreSQL**, or through a separate session-mode entry.

## What transaction mode breaks

| Feature | Replacement |
|---|---|
| `SET x = y` | `SET LOCAL` in the transaction, or `ALTER ROLE ... SET` |
| `pg_advisory_lock` | `pg_advisory_xact_lock` |
| `LISTEN` | Direct connection (`NOTIFY` works) |
| SQL-level `PREPARE` | Protocol-level prepared statements with `max_prepared_statements` above 0 |
| Temporary tables across transactions | `ON COMMIT DROP`, all in one transaction |
| `WITH HOLD` cursors | Keyset pagination |

Prepared statement support arrived in PgBouncer 1.21 and is on by default from 1.24. On older versions, disable server-side prepares in the driver.

## Pitfalls

- **A leaked `SET` reaches another user's request.** `server_reset_query` does not run in transaction mode, so a stray `SET search_path` or `SET statement_timeout` persists on the server connection. It appears as random failures in unrelated code.
- **One slow transaction pins a server connection.** Calling an HTTP API inside a transaction exhausts the pool with an idle database. Set `idle_in_transaction_session_timeout` in PostgreSQL.
- **PgBouncer is single-threaded.** When one core is saturated, run several processes with `so_reuseport = 1` and configure peering so that cancel requests reach the right one.
- **`unsupported startup parameter`** from JDBC and similar drivers is fixed with `ignore_startup_parameters = extra_float_digits`.
- **Raising `max_connections` instead** requires a restart, and thousands of backends cost memory and snapshot time.

## Verify

- `SHOW POOLS`: `cl_waiting` near 0 and `maxwait` below your latency budget at peak. Alert on `maxwait`.
- Load test at twice the expected clients. Database throughput should plateau, not fall.
- Restart PostgreSQL under load and time the recovery of clients.
- Run the integration suite through PgBouncer with a pool size of 1, which exposes leaked session state quickly.

## References

- [PgBouncer configuration](https://www.pgbouncer.org/config.html)
- [PgBouncer feature matrix by pooling mode](https://www.pgbouncer.org/features.html)
