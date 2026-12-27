---
name: implement-transactional-outbox-with-kafka
description: Publish Kafka events atomically with database writes using an outbox table plus a polling relay or Debezium. Use when events go missing or appear for rolled-back transactions, when code saves to the database and then calls producer.send, or when asked to fix the dual-write problem. Not for multi-step cross-service undo logic; see design-saga-compensations.
license: MIT
metadata:
  subcategory: async
  technologies: kafka, postgresql, mysql, debezium
  stage: implement
  level: senior
  environment: backend service
  tools: sql client, kafka cli
  outputs: outbox table migration, relay, failure tests
  related: build-idempotent-message-consumers, design-saga-compensations, design-kafka-topics-and-partitions, capture-database-changes-with-debezium
  version: '1.1'
  provenance: original
---

# Implement a transactional outbox with Kafka

End state: every committed business change yields its event at least once, a rolled-back change never yields one, and events for the same aggregate arrive in commit order.

## Discover

- Find every dual write: a repository or ORM save followed by a producer call in the same handler. Include `afterCommit` hooks. They only shrink the window, because a crash between commit and send still loses the event.
- Check whether the database already has CDC (logical replication slots, binlog readers) and who operates Kafka Connect. That decides the relay.
- Check what consumers do with duplicates today. The outbox gives at-least-once, so this matters before rollout, not after.

## Workflow

1. **Add the table**, or keep the project's existing outbox columns if it has one, in the same database and schema owner as the business tables, or the transaction cannot cover both.

   ```sql
   CREATE TABLE outbox (
     id             uuid PRIMARY KEY,
     seq            bigint GENERATED ALWAYS AS IDENTITY,
     aggregate_type text        NOT NULL,
     aggregate_id   text        NOT NULL,
     event_type     text        NOT NULL,
     payload        jsonb       NOT NULL,
     created_at     timestamptz NOT NULL DEFAULT now()
   );
   CREATE INDEX ON outbox (seq);
   ```

2. **Write the row in the business transaction.** Serialise the payload at that moment. Rebuilding it in the relay from current state publishes a later version of the entity under an earlier event.
3. **Relay with one of the two designs below.** Use `aggregate_id` as the Kafka key so one aggregate stays on one partition, and send `id` as a header for deduplication.
4. **Configure the producer** with `acks=all` and `enable.idempotence=true`. Delete or mark a row only after the broker acknowledges it.
5. **Make consumers idempotent** on the event `id` before turning the relay on.
6. **Cut over per event type**: write to the outbox with the relay disabled, compare rows with the events currently sent directly, then enable the relay and remove the direct send in the same release.

## Decisions

| | Polling relay | Debezium outbox event router |
|---|---|---|
| Choose when | Modest volume, no Kafka Connect, sub-second latency is not needed | Connect is already operated, or volume makes polling costly |
| Ordering | Yours to get right (see Pitfalls) | Follows the transaction log |
| Main risk | Lock contention and table bloat | An abandoned replication slot retains WAL until the primary's disk fills |
| Cleanup | Delete after acknowledgement | Rows can be deleted at once, since the insert is already in the log |

## Pitfalls

- **`WHERE seq > last_seen` skips events.** Identity values are assigned at insert but become visible at commit, so a slow transaction can commit a lower `seq` after the relay has moved past it. Select unsent rows and delete them after acknowledgement; do not keep a high-water mark.
- **Parallel pollers with `FOR UPDATE SKIP LOCKED` break per-aggregate order.** Run a single active relay, or shard pollers by a hash of `aggregate_id`.
- **One failing row stops the whole relay.** When a publish fails, skip the remaining rows of that aggregate in this pass and carry on with the others. That keeps per-aggregate order without a global stall. Cap attempts, then move the row to a dead-letter table and alert.
- **Table bloat.** Insert-and-delete churn needs more aggressive autovacuum on this table, or time partitions that are dropped.
- **Kafka transactions do not solve this.** They cover Kafka reads and writes, not your database commit.

## Verify

- Kill the process between commit and publish. The event appears after restart.
- Force a rollback after the outbox insert. No event appears.
- Kill the relay after the broker acknowledges but before the delete. The duplicate arrives and the consumer ignores it.
- Update one aggregate 1,000 times from concurrent clients. The consumer sees versions in commit order.
- Alert on the age of the oldest unsent row, and on replication slot lag if you use CDC.

## Rollback

Keep the direct-publish path behind a flag for one release. Switching back is safe only because consumers deduplicate on `id`. Drain the table before dropping it, and drop the replication slot explicitly when removing Debezium.

## References

- [Debezium outbox event router](https://debezium.io/documentation/reference/stable/transformations/outbox-event-router.html)
- [Kafka producer configuration](https://kafka.apache.org/documentation/#producerconfigs)
- [PostgreSQL replication slots](https://www.postgresql.org/docs/current/warm-standby.html#STREAMING-REPLICATION-SLOTS)
