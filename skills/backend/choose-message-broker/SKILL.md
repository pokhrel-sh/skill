---
name: choose-message-broker
description: Pick between Kafka, RabbitMQ, SQS/SNS, NATS JetStream, Redis Streams or a database table from ordering, replay, fan-out and operational needs, then prove it with a spike. Use when starting asynchronous messaging, debating "Kafka or Rabbit", outgrowing a queue, or needing replay or per-message retry that the current broker lacks. Not for topic and partition layout; see design-kafka-topics-and-partitions.
license: MIT
metadata:
  subcategory: async
  technologies: kafka, rabbitmq, sqs, nats, redis
  stage: design
  level: senior
  environment: backend service
  tools: load generator
  outputs: broker decision record, requirement sheet, failure spike results
  related: design-kafka-topics-and-partitions, build-reliable-background-jobs, handle-dead-letter-queues-and-replay, write-architecture-decision-records, design-event-driven-architecture
  version: '1.0'
  provenance: original
---

# Choose a message broker

End state: a decision record in which each requirement maps to a tested broker behaviour, with the operational owner named and the condition for revisiting it.

## First separate two shapes

- **Work queue**: each message is a task for one worker, then disappears. You need per-message acknowledgement, delay, retry and dead-lettering.
- **Event log**: each message is a fact many consumers read at their own pace. You need retention, replay and ordering per key.

Most bad choices come from using one shape for the other. Needing both often means two products, and that is acceptable.

## Workflow

1. **Fill in the requirement sheet** with numbers: peak messages per second, size at the 99th percentile, longest processing time, ordering scope (none, per key, global), consumers per message, replay window, tolerable loss, regions.
2. **Eliminate by hard limits**, using the table and the current vendor quotas page.
3. **Prefer what someone already operates.** A managed queue you understand beats a better broker nobody can restore at night.
4. **Spike the failure cases**, not throughput: kill a broker node mid-publish, stall a consumer, deliver a poison message, fill the disk.
5. **Write the exit condition**, for example "revisit when a third team needs replay".

## Decisions

| Leading need | Start with | Watch for |
|---|---|---|
| Simple tasks on AWS, no operations | SQS | 1 MiB messages, 14-day maximum retention, no replay, 12-hour visibility cap |
| One event to several AWS consumers | SNS or EventBridge into one SQS queue each | A queue per consumer, not a shared one |
| Routing rules, priorities, per-message acknowledgement | RabbitMQ quorum queues | Deep backlogs; keep queues short |
| Replay, stream processing, many readers, high volume | Kafka or a compatible service | Partition count caps parallelism in a consumer group |
| Light footprint, request-reply plus streams | NATS JetStream | Core NATS alone is at-most-once |
| Jobs tied to database writes, small scale | A table with `SKIP LOCKED` | Vacuum and polling load |
| Redis already present and some loss acceptable | Redis Streams | Asynchronous replication can lose acknowledged entries on failover |

## Facts that change the answer

- **Kafka share groups are production-ready from 4.2.** They give per-record acknowledgement and more consumers than partitions, at the price of per-partition order. Check client and managed-service support before relying on them.
- **RabbitMQ 4.x**: quorum queues drop or dead-letter a message after 20 failed deliveries by default. From 4.3 a `basic.nack` with requeue no longer counts, so a consumer relying on that limit can loop forever; use `basic.reject`. The acknowledgement timeout is 30 minutes by default.
- **SQS FIFO orders within a message group.** One group id for everything serialises the whole queue, and one stuck message blocks its group.

## Pitfalls

- **"Exactly once" on a feature list** covers the broker's own boundary. A database write or an email still needs idempotent consumers.
- **In classic Kafka consumer groups, a slow record blocks its partition**, and exceeding `max.poll.interval.ms` triggers a rebalance that slows everyone. Long tasks belong in a work queue.
- **Global ordering** means one partition and one consumer. Ask which entity really needs order.
- **Comparing hourly prices** while ignoring cross-zone traffic, retained storage and on-call time.
- **Large payloads** hurt every broker. Store the blob and send its reference.

## Verify

- For each requirement the record links a spike result or a quota page, not an opinion.
- During the node-kill test, published-and-confirmed minus received is zero, or matches the loss you accepted in writing.
- A consumer stopped for the longest expected outage catches up while live traffic continues, within a stated time.
- The person on call has restored the broker, or its topology, from code once.

## References

- [RabbitMQ quorum queues](https://www.rabbitmq.com/docs/quorum-queues)
- [Apache Kafka 4.2.0 release announcement](https://kafka.apache.org/blog/2026/02/17/apache-kafka-4.2.0-release-announcement/)
- [Amazon SQS message quotas](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/quotas-messages.html)
- [NATS JetStream](https://docs.nats.io/nats-concepts/jetstream)
