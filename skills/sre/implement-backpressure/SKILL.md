---
name: implement-backpressure
description: Bound every queue between producer and consumer and propagate "slow down" to the source in streams, thread pools, message consumers and gRPC. Use when memory climbs because a consumer is slower than its producer, a pipeline OOMs on large inputs, queue lag only grows, or consumers get kicked from a Kafka group while catching up. Not for rejecting external user traffic; see implement-load-shedding.
license: MIT
metadata:
  subcategory: resilience
  technologies: nodejs, java, python, kafka, grpc
  stage: implement
  level: senior
  environment: backend service
  tools: profiler, load generator
  outputs: bounded queues, flow control wiring, queue age metrics
  related: implement-load-shedding, isolate-failures-with-bulkheads, process-large-files-in-streams, model-capacity-with-queueing-theory, build-idempotent-message-consumers
  version: '1.0'
  provenance: original
---

# Implement backpressure

End state: with the consumer artificially slowed, the producer slows to match, memory stays flat, and the oldest waiting item never exceeds a stated age.

## Workflow

1. **Draw every buffer from source to sink**, including hidden ones: socket buffers, client library queues, executor queues, ORM batches, logger queues. Memory grows in the first unbounded one downstream of the fast stage.
2. **Find the unbounded defaults**

   | Component | Default that surprises |
   |---|---|
   | Java `Executors.newFixedThreadPool` | Unbounded task queue |
   | Python `asyncio.Queue()` | `maxsize=0` means infinite |
   | Python `StreamWriter.write` | Buffers without limit unless you `await writer.drain()` |
   | Node `writable.write()` | Returns `false` when full but still accepts the data |
   | RabbitMQ consumer | No prefetch limit, so the broker pushes everything |
   | gRPC Java `StreamObserver.onNext` | Queues without limit; check `isReady()` |

3. **Choose the policy per queue**: block the producer (it can wait), drop oldest (telemetry, positions), drop newest (user requests, together with shedding), or spill to a durable log (nothing may be lost). Write the choice next to the bound.
4. **Size by time, not count.** Capacity = service rate x the longest wait that is still useful. At 200 items/s and a 2 s tolerance that is 400. Bigger queues do not add throughput; they add latency.
5. **Wire the signal end to end.**

   ```javascript
   import { pipeline } from "node:stream/promises";
   await pipeline(source, transform, sink); // propagates pauses and errors
   ```

   In Java, a bounded `ArrayBlockingQueue` with `CallerRunsPolicy` makes the submitting thread do the work, which slows intake naturally unless that thread is an event loop.
6. **For Kafka, pause rather than stop polling.** Call `pause()` on the assigned partitions and keep calling `poll()` until the local buffer drains, then `resume()`. Halting `poll` beyond `max.poll.interval.ms` (5 minutes by default) triggers a rebalance and redelivery.
7. **End at something that can absorb it**: a durable log, a client told 429, or a scheduler that slows. If the source is the public internet, backpressure turns into load shedding at the edge.

## Pitfalls

- **Unlimited concurrency is an unbounded queue.** `Promise.all(items.map(fetch))` or one goroutine per message holds everything in memory at once. Use a semaphore or worker pool.
- **ThreadPoolExecutor growth rule.** Threads beyond `corePoolSize` start only when the queue is *full*, so with an unbounded queue `maximumPoolSize` never applies.
- **Deadlock through bounded cycles.** Two stages that feed each other and both block on full queues stop for ever. Make one direction non-blocking.
- **Blocking an event loop** as a form of backpressure stalls every other connection, including health checks.
- **Head-of-line blocking.** One slow tenant fills the shared queue. Partition by key or use fair queueing.
- **Autoscaling on CPU** ignores a worker blocked on I/O. Scale on queue age.

## Verify

- Slow the sink tenfold for 15 minutes under full input. Heap or RSS plateaus, input rate falls to the sink rate, and nothing is lost that policy says must be kept.
- Export depth, capacity and age of the oldest item for each queue; alert on age.
- After restoring speed, the time to drain matches backlog / (service rate - arrival rate).
- Kill the consumer mid-drain and confirm that bounded in-memory items are replayed from the durable source.

## References

- [Node.js: Backpressuring in streams](https://nodejs.org/learn/modules/backpressuring-in-streams)
- [AWS Builders' Library: Avoiding insurmountable queue backlogs](https://aws.amazon.com/builders-library/avoiding-insurmountable-queue-backlogs/)
- [Reactive Streams specification](https://www.reactive-streams.org/)
