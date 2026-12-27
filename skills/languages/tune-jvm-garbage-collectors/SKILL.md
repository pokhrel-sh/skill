---
name: tune-jvm-garbage-collectors
description: Choose a JVM collector and size the heap from GC logs, changing few flags. Use when GC pauses hurt p99, logs show "Pause Full", "To-space exhausted", humongous allocations or ZGC "Allocation Stall", a small container is unexpectedly running SerialGC, or someone copied twenty -XX flags. Not for leaks and OutOfMemoryError; see diagnose-jvm-memory-with-heap-dumps.
license: MIT
metadata:
  subcategory: jvm
  technologies: java, jvm, g1, zgc
  stage: optimize
  level: senior
  environment: backend service
  tools: gc logs, jfr, jcmd
  outputs: collector decision, minimal flag set, before and after pause data
  related: diagnose-jvm-memory-with-heap-dumps, adopt-java-virtual-threads, analyze-tail-latency, reduce-allocation-rate, set-kubernetes-requests-and-limits
  version: '1.0'
  provenance: original
---

# Tune JVM garbage collectors

End state: a collector chosen by measured need, a short flag list in which each entry has evidence, and a log that shows the improvement.

## Workflow

1. **Find out what is running.** `jcmd $PID VM.flags` and the first lines of the GC log. Before JDK 27 the JVM silently picks **SerialGC when it sees fewer than 2 processors or less than about 1.8 GB of memory**, which covers many containers. JDK 27 makes G1 the default everywhere (JEP 523).
2. **Log it.**

   ```text
   -Xlog:gc*,safepoint:file=/logs/gc.log:time,uptime,level,tags:filecount=10,filesize=50m
   ```

3. **Delete inherited flags and take a baseline** at production load. Settings tuned for CMS or JDK 8 often work against the current collector.
4. **Size from the live set.** Read heap occupancy after a full or completed mixed cycle. Start with `-Xmx` at 2 to 3 times that figure for G1 and more for ZGC, which needs headroom for allocation during concurrent work. Set `-Xms` equal to `-Xmx` in containers.
5. **Change one thing, compare the same load.** Track pause p99 and max, time in GC, and CPU.

## Decisions

| Situation | Collector |
|---|---|
| General services, pauses of tens to 200 ms acceptable | G1 |
| Pauses must stay in the low milliseconds, or the heap is very large | ZGC (generational; the only mode since JDK 24) |
| Batch jobs judged by total run time | ParallelGC |
| Tiny heap, one CPU, short-lived tools | SerialGC |

ZGC trades CPU and memory for pauses and cannot use compressed references. Below 32 GB, the same objects take more space than under G1.

## Read the log

- **`Pause Full (G1 Compaction Pause)`**: concurrent marking lost the race. Give more heap, or lower `InitiatingHeapOccupancyPercent` (45 is only the starting value; G1 adapts it).
- **`To-space exhausted` or `Evacuation Failure`**: no free regions to copy into. More heap, or `G1ReservePercent`.
- **`G1 Humongous Allocation`** as a cause: single objects of at least half a region. Raise `-XX:G1HeapRegionSize`, or better, stop building 10 MB arrays.
- **`Allocation Stall`** under ZGC: application threads waited for memory. It needs heap or CPU; ZGC has no pause target to adjust.
- **Long safepoint, short GC**: compare "Reaching safepoint" with "At safepoint". A slow approach is a code or host problem, such as a huge counted loop, swapping or CPU throttling, and no GC flag will help.

## Pitfalls

- **Setting `-Xmn` or `NewRatio` with G1** pins the young size and disables its ability to meet `MaxGCPauseMillis`.
- **Lowering `MaxGCPauseMillis` far below 200** shrinks the young generation, raises frequency and promotes short-lived objects, which ends in full GCs.
- **CPU limits throttle collector threads.** A pause where "real" far exceeds "user" divided by thread count is waiting for CPU.
- **Fixed `-Xmx` above the container limit** exits with 137 instead of an error. Prefer `MaxRAMPercentage`, leaving room for native memory.
- **Compact object headers** save heap without tuning: opt in through `-XX:+UseCompactObjectHeaders` on JDK 25, on by default in 27. Measure this separately from collector changes.
- **Halving the allocation rate usually beats any flag.** Check `jdk.ObjectAllocationSample` in JFR first.

## Verify

- Run at least one hour at peak rate, since old-generation problems do not appear in five-minute tests.
- The log contains no `Pause Full`, and application p99 improved, not merely GC time.
- A burst at 1.5 times peak load completes without stalls or evacuation failure.

## References

- [HotSpot GC tuning guide, JDK 25](https://docs.oracle.com/en/java/javase/25/gctuning/index.html)
- [JEP 523: Make G1 the default in all environments](https://openjdk.org/jeps/523)
- [JEP 490: Remove the non-generational mode of ZGC](https://openjdk.org/jeps/490)
- [JEP 534: Compact object headers by default](https://openjdk.org/jeps/534)
