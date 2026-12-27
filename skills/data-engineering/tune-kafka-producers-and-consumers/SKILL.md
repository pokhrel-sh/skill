---
name: tune-kafka-producers-and-consumers
description: Raise Kafka client throughput or cut latency and rebalances by reading client metrics before changing batching, compression, fetch and polling settings. Use when consumer lag grows, when a group rebalances repeatedly, on CommitFailedException or "max.poll.interval.ms exceeded", on producer TimeoutException, or when batches are tiny. Not for partition counts; see design-kafka-topics-and-partitions.
license: MIT
metadata:
  subcategory: streaming
  technologies: kafka, java
  stage: optimize
  level: senior
  environment: kafka clients
  tools: kafka cli, jmx
  outputs: baseline metrics, client configuration, before and after comparison
  related: design-kafka-topics-and-partitions, operate-kafka-clusters, build-idempotent-message-consumers, handle-dead-letter-queues-and-replay, achieve-exactly-once-stream-processing
  version: '1.0'
  provenance: original
---

# Tune Kafka producers and consumers

End state: the bottleneck is identified by a metric, one setting group is changed at a time, and lag or latency is measured again under the same load. Defaults are for the Java client 4.x.

## Workflow

1. **Locate the constraint.**

   | Observation | Constraint | Go to |
   |---|---|---|
   | Consumer `poll-idle-ratio-avg` near 0 | Your processing code | 2 |
   | Idle ratio near 1 while lag grows | Fetching or partition skew | 3 |
   | Producer `batch-size-avg` far below `batch.size` | Poor batching | 4 |
   | Producer `bufferpool-wait-ratio` above 0, or `record-queue-time-avg` rising | Broker or network cannot absorb the sends | Brokers first |

2. **Fix slow processing in the consumer.** Batch database writes per poll before anything else. Then lower `max.poll.records` (default 500) so a batch finishes inside `max.poll.interval.ms` (5 minutes). Raising the interval also works but delays detection of a stuck process by the same amount. For parallelism beyond the partition count, use worker threads with per-key queues, and commit only the lowest finished offset.
3. **Fix fetching.** `max.partition.fetch.bytes` (1 MB) limits each partition per fetch and matters when a few partitions hold the lag. Raise `fetch.min.bytes` to reduce request rate, with `fetch.max.wait.ms` (500) as the latency it can add.
4. **Fix batching.** `linger.ms` is 5 since Kafka 4.0 and was 0 before, so upgrade notes matter when comparing. For throughput try `linger.ms=20-50`, `batch.size=131072` to `262144` and `compression.type=zstd` or `lz4`. Larger batches improve the compression ratio too.
5. **Reduce rebalance cost.** Set `group.protocol=consumer` (production ready with 4.0 brokers, still opt-in on the client). It removes the stop-the-world step. A rolling restart converts a live group.

## Pitfalls

- **Rebalance loops are normally a poll problem, not a heartbeat problem.** Heartbeats come from a background thread, so increasing `session.timeout.ms` does nothing for a slow handler. Look at `time-between-poll-max`.
- **With `group.protocol=consumer`, the client rejects `session.timeout.ms`, `heartbeat.interval.ms` and `partition.assignment.strategy`.** They are broker or group settings now. Custom client-side assignors are unsupported.
- **The classic default assignor is `RangeAssignor`** even though the cooperative one is listed. You get cooperative rebalancing only after removing range from the list in one more rolling restart.
- **Idempotence can turn itself off.** If `enable.idempotence` is not set explicitly and you set `acks=1` or more than 5 in-flight requests, the producer runs without it and without an error. Set it explicitly so the conflict fails at startup.
- **`delivery.timeout.ms` (2 minutes) is the real retry budget.** Changing `retries` has no visible effect once the timeout is reached.
- **A topic-level `compression.type` other than `producer`** makes brokers recompress every batch. Leave it as `producer`.
- **Auto-commit acknowledges records your code has not finished** if you hand them to other threads.

## Verify

- Baseline and retest with the same payloads: `kafka-producer-perf-test.sh --topic "$TOPIC" --num-records 1000000 --record-size 1024 --throughput -1 --command-property bootstrap.servers="$BOOTSTRAP"`. Before 4.2 the last option is `--producer-props`.
- Lag per partition from `kafka-consumer-groups.sh --describe --group "$GROUP"` falls on all partitions. If only one stays high, the key is skewed and tuning will not help.
- p99 end-to-end latency is recorded alongside throughput, since batching trades one for the other.
- Restart one instance under load and record how long the others stop consuming.

## References

- [Producer configuration](https://kafka.apache.org/44/configuration/producer-configs/)
- [Consumer configuration](https://kafka.apache.org/44/configuration/consumer-configs/)
- [Consumer rebalance protocol](https://kafka.apache.org/44/operations/consumer-rebalance-protocol/)
- [Client monitoring metrics](https://kafka.apache.org/44/operations/monitoring/)
