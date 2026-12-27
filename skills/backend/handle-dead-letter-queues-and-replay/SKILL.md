---
name: handle-dead-letter-queues-and-replay
description: Route poison messages to a dead-letter queue without losing them, then diagnose and replay them safely on Kafka, RabbitMQ or SQS. Use when one bad message blocks a partition, when messages expire from or never reach the DLQ, when a requeue loop burns CPU, or when a DLQ backlog must be reprocessed after a fix. Not for making handlers duplicate-safe; see build-idempotent-message-consumers.
license: MIT
metadata:
  subcategory: async
  technologies: kafka, rabbitmq, sqs
  stage: operate
  level: senior
  environment: message broker
  tools: aws cli, rabbitmqctl, kafka cli
  outputs: failure classification, dlq configuration, replay runbook, alerts
  related: build-idempotent-message-consumers, choose-message-broker, implement-retries-with-backoff-and-jitter, implement-circuit-breakers
  version: '1.0'
  provenance: original
---

# Handle dead-letter queues and replay

End state: a poison message leaves the main flow within a bounded number of attempts, keeps enough context to be explained, and can be replayed to the one consumer that failed.

## Workflow

1. **Classify before counting attempts.** Schema or validation errors go straight to the DLQ. Timeouts and 503s retry with backoff. If the dependency is down, *pause consumption*: every message will fail, and dead-lettering them all converts an outage into a replay project.
2. **Set the attempt limit from the outage you want to ride out**, not from a habit of three. Total retry time, including delays, should exceed a normal dependency restart.
3. **Store an envelope**: original topic or queue, partition, offset, key, headers, consumer name and build, exception class, first and last failure time, trace ID.
4. **Acknowledge the original only after the DLQ write is confirmed.** If that write fails, stop and retry; do not skip.
5. **Alert on arrival rate and on oldest age**, and name an owner per queue. A DLQ nobody reads is a delayed delete.
6. **Replay deliberately**: fix, sample ten messages, check that they succeed, then release at a capped rate well below normal throughput. Tag the messages as replays so a second failure is parked rather than cycled.

   ```bash
   aws sqs start-message-move-task --source-arn "$DLQ_ARN" \
     --max-number-of-messages-per-second 20
   ```

7. **On Kafka, replay to a retry topic owned by the failing group.** Republishing to the source topic makes every other group process the event again.

## Decisions

- **Ordered streams:** once a message for a key is dead-lettered, later messages for that key apply on top of a gap. Either park the whole key until the first is resolved, or use state-carrying events with versions so that the gap heals.
- **Discard is valid** for superseded events. Record who decided and the reason.

## Pitfalls

- **SQS standard queues keep the original enqueue time**, so time already spent in the source queue counts against DLQ retention. Set the DLQ to the 14-day maximum. FIFO queues reset the timestamp on the move.
- **SQS counts receives, not failures.** Polling in the console, or prefetched messages whose visibility expires, raises the receive count, and healthy messages land in the DLQ.
- **RabbitMQ quorum queues dead-letter at-most-once by default.** Loss-free transfer needs `dead-letter-strategy: at-least-once` together with `overflow: reject-publish`.
- **RabbitMQ 4.0+ applies a delivery limit of 20 on quorum queues.** With no dead-letter exchange configured, the message is dropped.
- **RabbitMQ 4.3 changed `basic.nack`.** Requeueing with it no longer counts towards the limit, so an old loop can spin forever. Use `basic.reject` for a failed attempt.
- **Kafka share groups stop delivering after five attempts** (`share.delivery.count.limit`). Kafka 4.4 can write those records to `errors.deadletterqueue.topic.name`, but `errors.deadletterqueue.copy.record.enable` defaults to `false`, which leaves only context headers and no payload to replay.
- **DLQs outlive deletion requests.** Payloads hold personal data, so apply the same access and retention rules as the source.

## Verify

- Publish a malformed message between two valid ones; both valid ones complete and the bad one appears with a full envelope.
- Block the DLQ destination and confirm that the source message is not acknowledged.
- Replay a staging batch twice; the second run changes nothing.
- After a production replay: source DLQ depth is zero, the park queue holds only explained items, and downstream error rate stayed flat.

## References

- [Amazon SQS dead-letter queues](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/sqs-dead-letter-queues.html)
- [RabbitMQ quorum queues: poison messages and dead lettering](https://www.rabbitmq.com/docs/quorum-queues)
- [Kafka 4.4 share group configuration](https://kafka.apache.org/44/configuration/group-configs/)
