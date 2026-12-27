---
name: manage-event-time-and-watermarks
description: Choose timestamps, out-of-orderness bounds, idleness and late-data handling so windows close on time and lose a known amount of data. Use when windows never fire, when results are missing the last events, when late records are dropped silently, when one idle Kafka partition stalls a job, or when event-time joins grow. Covers Flink and Spark Structured Streaming.
license: MIT
metadata:
  subcategory: streaming
  technologies: flink, spark, kafka
  stage: implement
  level: senior
  environment: stream processing
  tools: flink web ui, spark ui
  outputs: lateness measurement, watermark strategy, late-data policy
  related: build-flink-stateful-jobs, achieve-exactly-once-stream-processing, handle-time-zones-and-calendars-correctly, design-event-tracking-plans
  version: '1.0'
  provenance: original
---

# Manage event time and watermarks

End state: a documented trade between delay and completeness, for example "results at 5 minutes, 99.9% complete, later events go to a correction path", with a metric for each part.

## Workflow

1. **Measure lateness first.** From stored raw data compute `arrival_time - event_time` and read p50, p99, p99.9 and max, split by source or platform. Mobile clients often have a separate population hours or days late. No bound should be chosen to cover it.
2. **Set the bound near the percentile you agreed to**, not near the maximum. Every second of bound is a second of delay for every window.
3. **Assign watermarks in the source**, so they are tracked per Kafka partition. Assigning them after a `map` merges partitions first, and normal read-speed differences then look like disorder.

   ```java
   WatermarkStrategy.<Event>forBoundedOutOfOrderness(Duration.ofMinutes(2))
       .withTimestampAssigner((e, ts) -> e.occurredAtMillis())
       .withIdleness(Duration.ofMinutes(1));
   ```

4. **Reject impossible timestamps** before assignment. One device with a clock in 2031 moves the watermark forward, and from then on all correct events count as late. Clamp or divert anything beyond now plus a few minutes.
5. **Decide what happens to late events**: update the window with `allowedLateness`, capture with `sideOutputLateData`, or accept the loss. The default is to drop them silently.
6. **Send late events somewhere queryable** and let a daily batch correct the aggregates.

## Why windows do not fire

The operator's watermark is the *minimum* across all inputs. Check in this order:

- **A partition with no data.** Its watermark never advances. `withIdleness` excludes it. In Flink SQL the equivalent is `table.exec.source.idle-timeout`, which is off by default.
- **More source subtasks than partitions.** The extra subtasks have nothing to read and also hold the minimum without idleness.
- **The whole topic went quiet.** A watermark only advances with events, so the last window stays open until the next one arrives. This is why tests with a finite input appear to lose the final window.
- **Seconds given as milliseconds.** Timestamps land in January 1970.
- **Spark append mode** emits a window only after the watermark passes its end, so output is one bound later than people expect.

## Pitfalls

- **Idleness has its own cost.** When an idle partition resumes with older events, the watermark has moved on and they are late. Keep the idle timeout longer than normal gaps in that partition.
- **Replays run at different speeds per partition.** One fast source fills state with future windows. `withWatermarkAlignment("group", maxDrift, updateInterval)` pauses the leaders.
- **Spark with several watermarked inputs uses the slowest by default.** Setting `spark.sql.streaming.multipleWatermarkPolicy=max` keeps things moving by dropping the slow stream's data.
- **Spark's delay is a one-sided guarantee.** Data within the threshold is never dropped. Data beyond it may or may not be, so tests must not assert that it is.
- **Interval joins need bounds on both sides.** Without a time range and watermarks on each input, neither side's state can be cleaned.
- **`allowedLateness` emits a window more than once.** The sink must upsert on window and key, not append.

## Verify

- Unit-test with a hand-ordered stream: on time, late within bound, late beyond bound, and an advance of the watermark. Assert the main and side outputs.
- Graph `currentInputWatermark` per operator as lag behind the wall clock, and alert when it exceeds bound plus idle timeout.
- Alert on `numLateRecordsDropped` as a ratio of input, against the percentage you agreed in step 1.
- Stop production to one partition in staging. Other windows must continue to close.

## References

- [Flink: generating watermarks](https://nightlies.apache.org/flink/flink-docs-stable/docs/dev/datastream/event-time/generating_watermarks/)
- [Flink: windows and allowed lateness](https://nightlies.apache.org/flink/flink-docs-stable/docs/dev/datastream/operators/windows/)
- [Spark Structured Streaming: watermarking](https://spark.apache.org/docs/latest/streaming/apis-on-dataframes-and-datasets.html)
