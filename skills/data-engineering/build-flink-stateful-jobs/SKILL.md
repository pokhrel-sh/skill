---
name: build-flink-stateful-jobs
description: Write Apache Flink 2.x jobs whose state stays bounded, checkpoints finish and savepoints survive code changes. Use when checkpoints time out or grow, when a restored job loses state, when "cannot map checkpoint/savepoint state" appears, when RocksDB state grows without limit, or when parallelism cannot be raised. Not for late data rules; see manage-event-time-and-watermarks.
license: MIT
metadata:
  subcategory: streaming
  technologies: flink, java
  stage: implement
  level: senior
  environment: flink
  tools: flink cli, flink web ui
  outputs: job with uids and state TTL, checkpoint configuration, upgrade runbook
  related: manage-event-time-and-watermarks, achieve-exactly-once-stream-processing, design-kafka-topics-and-partitions, checkpoint-long-running-jobs
  version: '1.0'
  provenance: original
---

# Build Flink stateful jobs

End state: state size has a known ceiling, checkpoints complete well inside their interval, and a new version of the job starts from the old state. Defaults below are from the current stable docs (Flink 2.4).

## Workflow

1. **Estimate state before coding**: live keys x bytes per key x retention. If "live keys" has no bound, design the expiry now.
2. **Give every operator a `uid`.** Without one, Flink derives the ID from the graph topology, and inserting a `map` can shift the IDs, so state attaches to nothing or to the wrong operator. This includes sources, sinks and windows.
3. **Fix `pipeline.max-parallelism` before the first production run.** It is the number of key groups and cannot be changed later without discarding state. When unset, Flink derives it from the initial parallelism with a floor of 128, which then caps scaling. Pick something like 720 or 1440, which divides evenly by many parallelisms.
4. **Expire state.** Use `StateTtlConfig` for "forget after inactivity" and event-time timers for business deadlines. In SQL jobs set `table.exec.state.ttl`, because by default regular joins and unbounded aggregations keep every key forever.
5. **Configure checkpoints** explicitly:

   ```yaml
   state.backend.type: rocksdb
   execution.checkpointing.interval: 1 min
   execution.checkpointing.min-pause: 30 s
   execution.checkpointing.incremental: true
   execution.checkpointing.dir: s3://BUCKET/checkpoints
   execution.checkpointing.externalized-checkpoint-retention: RETAIN_ON_CANCELLATION
   execution.checkpointing.tolerable-failed-checkpoints: 3
   ```

6. **Deploy with a savepoint**: `flink stop --savepointPath "$DIR" "$JOB_ID"`, then `flink run -s "$SAVEPOINT" ...`.

## Defaults that hurt

| Setting | Default | Consequence |
|---|---|---|
| `state.backend.type` | `hashmap` | State lives on the JVM heap, and growth ends in `OutOfMemoryError` |
| `execution.checkpointing.incremental` | `false` | Every checkpoint uploads the full state |
| Externalized retention | none | Cancelling the job deletes its checkpoints |
| `tolerable-failed-checkpoints` | 0 | One timed-out checkpoint (10 minutes) restarts the job, which makes the next one slower |

## Pitfalls

- **Slow checkpoints are usually backpressure.** Barriers queue behind data. Compare *alignment* or *start delay* with *async duration* in the UI. High start delay means fix the slow operator or enable unaligned checkpoints. High async duration means state upload is the limit.
- **State TTL uses processing time only.** During a replay of old data, nothing expires until wall-clock time passes, so a backfill holds far more state than production does.
- **TTL is refreshed on write, not on read,** unless you choose `OnReadAndWrite`.
- **`--allowNonRestoredState` hides mistakes.** It starts happily with an empty operator after a changed `uid`. Use it only when you removed an operator on purpose.
- **SQL jobs have weak upgrade guarantees.** A changed query or a new Flink version can produce a different plan that rejects the old state. Plan for reprocessing or run old and new side by side.
- **Kryo fallback makes state hard to evolve.** Use POJOs or Avro types, and set `pipeline.generic-types: false` so a fallback fails at build time.
- **A constant or low-cardinality key** puts all state in one subtask. Pre-aggregate on `(key, salt)` first.

## Verify

- Take a savepoint, deploy a version with one added stateless operator, restore *without* the allow flag, and check a known key's value.
- Restore at a different parallelism.
- Chart checkpoint size for at least two TTL periods. It should level off.
- Kill a TaskManager under load and time the recovery against your objective.

## References

- [Working with state and TTL](https://nightlies.apache.org/flink/flink-docs-stable/docs/dev/datastream/fault-tolerance/state/)
- [Savepoints](https://nightlies.apache.org/flink/flink-docs-stable/docs/ops/state/savepoints/)
- [Configuration reference](https://nightlies.apache.org/flink/flink-docs-stable/docs/deployment/config/)
- [Production readiness checklist](https://nightlies.apache.org/flink/flink-docs-stable/docs/ops/production_ready/)
