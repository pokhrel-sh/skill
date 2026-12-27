---
name: build-idempotent-message-consumers
description: Make queue and stream consumers safe under redelivery with an inbox table, version guards and derived idempotency keys. Use when duplicate Kafka, SQS or RabbitMQ messages cause double charges or double counts, when a rebalance replays a batch, or when a Redis "already processed" flag loses messages after a crash. Not for HTTP request retries; see implement-idempotency-keys.
license: MIT
metadata:
  subcategory: async
  technologies: kafka, rabbitmq, sqs, postgresql
  stage: implement
  level: senior
  environment: backend service
  tools: sql client, kafka cli
  outputs: inbox migration, consumer changes, crash and duplicate tests
  related: implement-transactional-outbox-with-kafka, handle-dead-letter-queues-and-replay, design-idempotent-distributed-operations, tune-kafka-producers-and-consumers
  version: '1.0'
  provenance: original
---

# Build idempotent message consumers

End state: any message can arrive again, late, or on two workers at once, and the stored state and external effects match a single delivery.

## Discover

- Where is the acknowledgement relative to the database commit? In Kafka clients `enable.auto.commit` defaults to `true`; handing records to a thread pool then commits offsets for work that has not happened.
- Which identifier survives a retry? Topic, partition and offset do not: a producer that times out and publishes again gives the same event a new offset. Use an ID minted by the producer with the business change.
- What does the handler touch outside its database: HTTP calls, email, other topics?

## Workflow

1. **Record the message and its effects in one transaction.**

   ```sql
   CREATE TABLE inbox (
     consumer     text        NOT NULL,
     message_id   uuid        NOT NULL,
     processed_at timestamptz NOT NULL DEFAULT now(),
     PRIMARY KEY (consumer, message_id)
   );

   BEGIN;
   INSERT INTO inbox (consumer, message_id) VALUES ('stock', $1)
     ON CONFLICT DO NOTHING;      -- 0 rows: duplicate, commit and ack
   UPDATE stock SET qty = qty - $2 WHERE sku = $3;
   COMMIT;
   ```

   The insert comes first. A concurrent duplicate blocks on the primary key until the first transaction finishes, so there is no gap between checking and acting.
2. **Acknowledge after the commit**, never before. A crash in between produces a duplicate, which step 1 absorbs.
3. **Key by consumer as well as message.** Two handlers sharing one table without the `consumer` column silently disable each other.
4. **Give each external call a derived key**, such as `message_id` plus the step name, and pass it as the provider's idempotency key. The inbox row cannot roll back an HTTP request.
5. **Prune by age**, keeping rows longer than the oldest message that could return: topic retention plus the dead-letter replay window. Delete in batches; partitioning by `processed_at` would force that column into the primary key and break uniqueness.

## Decisions

| Handler shape | Protection |
|---|---|
| Sets absolute state from the event | `UPDATE ... WHERE version < $new`; no inbox needed, and stale events are rejected as well |
| Increments, appends, or triggers effects | Inbox row in the same transaction |
| Store has no transactions with the inbox | Conditional write on the target item, holding the last applied ID or version |
| Reads and writes Kafka only | Kafka transactions with `read_committed` consumers |

## Pitfalls

- **`SET NX` in Redis before the work turns duplicates into losses.** The process dies after setting the flag, and redelivery is skipped as "done".
- **Slow handlers create their own duplicates.** Exceeding `max.poll.interval.ms` (5 minutes by default) or an SQS visibility timeout (30 seconds by default) hands the message to a second worker while the first is still running.
- **SQS FIFO deduplication covers five minutes**, and only on send. It does not replace consumer-side checks.
- **RabbitMQ's `redelivered` flag is a hint**; a publisher retry produces a duplicate without it.
- **Under `REPEATABLE READ`**, the conflicting insert raises a serialization failure instead of affecting zero rows. Retry the transaction.
- **Swallowing a handler error after the inbox insert** commits the marker without the effect.

## Verify

- Publish one ID to two workers at the same instant, fifty times; the effect count stays at one.
- `kill -9` the consumer between commit and acknowledgement, then restart: one duplicate is logged and state is unchanged.
- Reset a staging group with `kafka-consumer-groups.sh --reset-offsets --to-datetime` and compare table checksums before and after the replay.
- Emit a counter for skipped duplicates. A permanent zero suggests the check never runs.

## References

- [Kafka consumer configuration](https://kafka.apache.org/43/configuration/consumer-configs/)
- [Idempotent consumer pattern](https://microservices.io/patterns/communication-style/idempotent-consumer.html)
- [PostgreSQL INSERT with ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html#SQL-ON-CONFLICT)
