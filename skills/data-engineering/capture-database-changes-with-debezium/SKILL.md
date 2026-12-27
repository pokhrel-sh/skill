---
name: capture-database-changes-with-debezium
description: Stream row changes from PostgreSQL or MySQL into Kafka with Debezium without filling the source disk, losing deletes or corrupting large columns. Use when a replication slot retains WAL, when __debezium_unavailable_value appears in the warehouse, when a connector fails after a database failover, or when setting up CDC for the first time. Not for publishing domain events; see implement-transactional-outbox-with-kafka.
license: MIT
metadata:
  subcategory: streaming
  technologies: debezium, kafka, postgresql, mysql
  stage: implement
  level: senior
  environment: kafka connect
  tools: psql, kafka connect rest api
  outputs: connector configuration, slot monitoring, sink merge rule, recovery runbook
  related: implement-transactional-outbox-with-kafka, build-incremental-data-loads, design-kafka-topics-and-partitions, operate-mysql-replication-and-failover, fail-over-database-replicas
  version: '1.0'
  provenance: original
---

# Capture database changes with Debezium

End state: every committed change reaches Kafka in per-key order, the source database is protected if the connector stops, and the target table matches the source after inserts, updates and deletes. Details are for Debezium 3.x.

## Prepare the source

- **PostgreSQL**: `wal_level=logical`, a role with `REPLICATION`, and a publication you create yourself for the chosen tables. The connector's default, `publication.autocreate.mode=all_tables`, needs superuser and captures everything. Use `filtered` or a named publication.
- **Set `max_slot_wal_keep_size`.** The default of -1 lets a stopped connector fill the primary's disk. With a limit, the slot is invalidated instead, and you take a new snapshot rather than an outage. Choose the limit from WAL per hour times your longest acceptable repair time.
- **MySQL**: `binlog_format=ROW`, `binlog_row_image=FULL`, and `binlog_expire_logs_seconds` longer than your longest connector outage.

## Workflow

1. Start with one low-risk table and this shape:

   ```json
   {
     "connector.class": "io.debezium.connector.postgresql.PostgresConnector",
     "plugin.name": "pgoutput",
     "topic.prefix": "shop",
     "slot.name": "debezium_shop",
     "publication.name": "debezium_shop",
     "publication.autocreate.mode": "disabled",
     "table.include.list": "public.orders,public.debezium_heartbeat",
     "heartbeat.interval.ms": "10000",
     "heartbeat.action.query": "UPDATE public.debezium_heartbeat SET ts = now() WHERE id = 1",
     "slot.failover": "true"
   }
   ```

2. **Keep the heartbeat even if traffic is high today.** WAL is shared by the whole server, and the slot only advances when the connector sees a change in *its* tables. A quiet captured table beside a busy one retains WAL without limit. The heartbeat table must be in the publication.
3. **Add tables later with an incremental snapshot** through the signalling table. It runs beside streaming and resumes after interruption, but do not change that table's schema while it runs.
4. **Write the sink as a merge**: take the newest event per key by source position (`source.lsn`, or binlog file and position), apply deletes, and ignore events older than the stored position.

## Pitfalls

- **Unchanged TOAST columns arrive as `__debezium_unavailable_value`.** PostgreSQL omits large values that an update did not touch. A naive sink overwrites a real document with that text. Keep the old value when the placeholder appears, or set `REPLICA IDENTITY FULL` and accept more WAL.
- **Delete events carry only the primary key** under the default replica identity, and tables without a key give no usable delete at all.
- **The event-flattening SMT changes delete handling.** Set `delete.tombstone.handling.mode` on purpose. `drop` loses deletes downstream.
- **PostgreSQL failover used to lose the slot.** `slot.failover` works only with PostgreSQL 17+ and standby slot synchronisation. On older versions, plan a new snapshot.
- **With the default `offset.mismatch.strategy=no_validation`, a recreated slot on PostgreSQL 15+ continues from the slot position and skips the gap silently.** `trust_offset` makes the connector fail instead.
- **Deleting a connector does not drop its slot.** Remove it with `pg_drop_replication_slot`.
- **Decimals default to an encoded byte form** (`decimal.handling.mode=precise`) that many JSON consumers cannot read.

## Verify

- Alert on `pg_wal_lsn_diff(pg_current_wal_lsn(), restart_lsn)` per slot, and on `wal_status` other than `reserved`.
- Stop the connector for an hour under write load, restart it, and reconcile counts and checksums with the source.
- Update one small column in a row that holds a large text value. The large value survives in the target.
- Insert, update twice and delete one key quickly. The target has no row.

## References

- [Debezium PostgreSQL connector](https://debezium.io/documentation/reference/stable/connectors/postgresql.html)
- [Debezium MySQL connector](https://debezium.io/documentation/reference/stable/connectors/mysql.html)
- [Event flattening](https://debezium.io/documentation/reference/stable/transformations/event-flattening.html)
- [PostgreSQL replication settings](https://www.postgresql.org/docs/current/runtime-config-replication.html)
