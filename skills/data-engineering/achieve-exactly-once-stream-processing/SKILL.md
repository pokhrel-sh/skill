---
name: achieve-exactly-once-stream-processing
description: Get effectively-once results from Kafka Streams, Flink or Spark Structured Streaming by matching the guarantee to the sink, with correct transaction timeouts and isolation levels. Use when a restart duplicates output, when a Flink KafkaSink fails with a transaction timeout error, when read_committed consumers stall, or when someone claims a pipeline is exactly-once.
license: MIT
metadata:
  subcategory: streaming
  technologies: kafka, flink, spark
  stage: design
  level: senior
  environment: stream processing
  tools: kafka cli
  outputs: guarantee per sink, transaction settings, failure tests
  related: build-flink-stateful-jobs, build-idempotent-message-consumers, implement-transactional-outbox-with-kafka, manage-event-time-and-watermarks, tune-kafka-producers-and-consumers
  version: '1.0'
  provenance: original
---

# Achieve exactly-once stream processing

End state: for each output of the job, a statement of what happens to it on a crash, backed by a kill test. "Exactly-once" always means the *effects* are applied once. Records may still be processed again.

## Workflow

1. **List every effect**, including HTTP calls, cache writes and metrics counters. The engine's guarantee covers its own state and supported sinks only.
2. **Check that the source can replay** from a stored position. A push source without replay limits you to at-most-once or to an ingestion log placed in front of it.
3. **Choose per sink** from the table.
4. **Set the reader side.** Kafka consumers default to `isolation.level=read_uncommitted` and see aborted records, which makes a correct transactional producer look broken.
5. **Align the timeouts** (see Flink below) before going live.
6. **Kill-test** each sink.

## Decisions

| Path | Mechanism | Cost |
|---|---|---|
| Kafka to Kafka, simple logic | Kafka Streams `processing.guarantee=exactly_once_v2` | Commit interval becomes 100 ms, which adds small transactions |
| Kafka to Kafka in Flink | `KafkaSink` with `DeliveryGuarantee.EXACTLY_ONCE` | Output becomes visible only when a checkpoint completes |
| Any engine to a keyed store | At-least-once plus upsert on a deterministic key | None. Prefer this when possible |
| Spark `foreachBatch` | At-least-once by itself. Store `batchId` with the data, or use Delta's `txnAppId` and `txnVersion` options | One extra column or option |
| To an HTTP API | Idempotency key derived from the event ID | The API must support it |

## Flink with Kafka

- `KafkaSink` uses `DeliveryGuarantee.NONE` unless you set it, and that can lose data as well as duplicate it.
- The sink requests a one-hour transaction timeout, while brokers allow at most 15 minutes (`transaction.max.timeout.ms=900000`). The job fails at startup until you lower `transaction.timeout.ms` on the producer or raise the broker limit.
- The timeout must exceed the longest checkpoint *plus* the longest restart. If a job is down for longer, the broker aborts pre-committed transactions and that output is lost, although the Kafka offsets have moved on.
- `setTransactionalIdPrefix` must be unique per application in the Kafka cluster. Two jobs with one prefix fence each other, seen as `ProducerFencedException`.

## Pitfalls

- **An open transaction blocks everyone who reads committed data.** Consumers stop at the last stable offset. Lag grows on one partition while the producer looks healthy. Find the cause with `kafka-transactions.sh find-hanging` and abort it deliberately.
- **Aggregates that add (`total = total + x`) are not idempotent.** Write the absolute value for the window, keyed by window start, instead of an increment.
- **Producer idempotence is not enough.** It removes duplicates from network retries inside one producer session, not from the application reprocessing input after a crash.
- **Nondeterministic keys defeat upserts.** A UUID or processing time generated in the job differs on replay.
- **Kafka transactions do not span clusters or databases.** Consume from A and produce to B cannot be atomic.

## Verify

- Generate N numbered events, kill the process with SIGKILL at random at least 20 times during the run, then assert that every number appears once in the output read with `read_committed`.
- Repeat with a kill during a checkpoint, and with an outage longer than the usual restart.
- Compare output using `read_uncommitted`. Seeing more records there confirms aborted transactions really occurred and the test exercised the path.
- Alert on the age of the last completed checkpoint, since visibility depends on it.

## References

- [Flink Kafka connector, fault tolerance](https://nightlies.apache.org/flink/flink-docs-stable/docs/connectors/datastream/kafka/)
- [Kafka Streams configuration](https://kafka.apache.org/44/streams/developer-guide/config-streams/)
- [Kafka transaction protocol](https://kafka.apache.org/44/operations/transaction-protocol/)
- [Delta Lake idempotent streaming writes](https://docs.delta.io/delta-streaming/)
