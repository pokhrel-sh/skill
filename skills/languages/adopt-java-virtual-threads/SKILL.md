---
name: adopt-java-virtual-threads
description: Move blocking Java services onto virtual threads and keep the limits that thread pools used to provide. Use when adopting newVirtualThreadPerTaskExecutor or spring.threads.virtual.enabled, when throughput stalls from carrier pinning, when the database is flooded after the switch, or when choosing between JDK 21 and 25 for it. Not for GC choice; see tune-jvm-garbage-collectors.
license: MIT
metadata:
  subcategory: jvm
  technologies: java, jvm, spring
  stage: migrate
  level: senior
  environment: backend service
  tools: jfr, jcmd
  outputs: migration decision, concurrency limits, pinning report, load test comparison
  related: tune-jvm-garbage-collectors, structure-kotlin-coroutines-and-flows, isolate-failures-with-bulkheads, choose-python-concurrency-model, design-realistic-load-tests
  version: '1.0'
  provenance: original
---

# Adopt Java virtual threads

End state: request handling runs on virtual threads, every scarce downstream has an explicit limit, and JFR shows no significant pinning under load.

## Discover

- `java -version` in the running container. **On JDK 21 to 23, blocking inside `synchronized` pins the carrier; JDK 24 removed that (JEP 491).** This decides most of the migration effort.
- Count platform threads and their state at peak. If the pool is not exhausted, or CPU is the bottleneck, virtual threads will not raise throughput. The gain appears with thousands of concurrent blocked tasks.
- List every fixed pool. Each is also a hidden concurrency limit on something.

## Workflow

1. **Prefer JDK 25 (LTS) or later.** On 21, first upgrade the JDBC driver, HTTP client and connection pool to releases that replaced `synchronized` around I/O with `ReentrantLock`.
2. **Write down the limit each pool was enforcing**, then recreate it as a `Semaphore` beside the resource. Connection pools already limit themselves; leave those alone and shorten the acquire timeout, because waiting is now free and queues grow silently.
3. **Switch the executor**: `Executors.newVirtualThreadPerTaskExecutor()`, or `spring.threads.virtual.enabled=true` with Spring Boot 3.2+. Never pool virtual threads.
4. **Keep CPU-bound work on a bounded platform pool.** The scheduler does not preempt, so a few compute tasks occupy all carriers, which by default equal the available processors.
5. **Audit `ThreadLocal`.** Context values are fine. Caches of buffers, parsers or `SimpleDateFormat` become one instance per task. Scoped values are final in JDK 25.
6. **Bring back back-pressure at the edge.** A 200-thread server used to refuse work by queueing; now it accepts everything. Cap in-flight requests.

## Observe

```bash
jcmd $PID Thread.dump_to_file -format=json /tmp/threads.json
jcmd $PID JFR.start duration=120s filename=/tmp/vt.jfr
jfr print --events jdk.VirtualThreadPinned,jdk.VirtualThreadSubmitFailed /tmp/vt.jfr
```

`jstack` and `jcmd Thread.print` list carriers but not unmounted virtual threads, so a hung service looks idle in them. The pinned event is recorded by default above 20 ms.

## Pitfalls

- **The JDK 21 freeze**: all carriers are pinned waiting for a lock whose owner is a virtual thread that cannot be mounted. Nothing progresses and CPU is zero. Upgrading is the fix; raising `jdk.virtualThreadScheduler.parallelism` only delays it.
- **`-Djdk.tracePinnedThreads` is gone from JDK 24.** Use the JFR event, which also covers the remaining cases: native frames on the stack, class initialisers and class loading.
- **Ordinary file I/O can hold the carrier.** The runtime compensates by adding carriers up to `jdk.virtualThreadScheduler.maxPoolSize` (256), so heavy disk work belongs on its own pool.
- **Structured concurrency is still a preview API** in JDK 25 to 27 and has changed between releases. Isolate it behind your own helper, or wait.
- **Thread names are empty by default**, so log lines lose the thread column. Create the factory with `Thread.ofVirtual().name("req-", 0).factory()`.
- **Pool metrics go flat.** Dashboards watching active threads need replacing with in-flight requests and semaphore wait time.

## Verify

- Load test old and new builds with the same open arrival rate, adding 200 ms of latency to a downstream. Compare throughput, p99, and the maximum concurrent connections seen by that downstream.
- JFR during the test shows no recurring `jdk.VirtualThreadPinned` stack.
- Block a dependency completely for a minute. Heap stays bounded, excess requests are rejected, and the service recovers on its own.

## References

- [Oracle: virtual threads guide, JDK 25](https://docs.oracle.com/en/java/javase/25/core/virtual-threads.html)
- [JEP 444: Virtual Threads](https://openjdk.org/jeps/444)
- [JEP 491: Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491)
