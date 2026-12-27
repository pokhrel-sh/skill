---
name: diagnose-jvm-memory-with-heap-dumps
description: Explain JVM memory growth or OutOfMemoryError by separating heap from native memory and reading a heap dump by retained size. Use when you see "Java heap space", "Metaspace" or "Direct buffer memory", when the container is OOMKilled with exit 137 but no dump exists, or when old generation grows after each full GC. Not for pause times; see tune-jvm-garbage-collectors.
license: MIT
metadata:
  subcategory: jvm
  technologies: java, jvm
  stage: debug
  level: mid
  environment: backend service
  tools: jcmd, eclipse mat, jfr
  outputs: retained-size analysis, leak path, fix and proof
  related: tune-jvm-garbage-collectors, diagnose-unexplained-memory-growth, diagnose-kubernetes-memory-pressure, profile-heap-growth, find-nodejs-memory-leaks
  version: '1.0'
  provenance: original
---

# Diagnose JVM memory with heap dumps

End state: the growing memory is attributed to one owner (a named object path or a native category), and the same measurement after the fix is flat.

## Workflow

1. **Classify before dumping.** The message picks the tool.

   | Symptom | Where to look |
   |---|---|
   | `Java heap space` | Heap dump |
   | `GC overhead limit exceeded` | Heap dump; the heap is full of live data (Parallel GC only) |
   | `Metaspace` | Class loader leak: `jcmd PID VM.classloader_stats` |
   | `Direct buffer memory` | Buffers held by NIO or Netty; limit defaults to the max heap size |
   | `unable to create native thread` | Thread count and pid limits; not heap |
   | Exit 137, no Java error | Process above the cgroup limit: heap plus native |

2. **For exit 137, compare heap with resident memory.** If used heap stays well under `-Xmx` while RSS climbs, a heap dump will show nothing. Start with `-XX:NativeMemoryTracking=summary`, then:

   ```bash
   jcmd $PID VM.native_memory baseline
   sleep 3600
   jcmd $PID VM.native_memory summary.diff
   ```

   Growth in RSS that NMT does not account for comes from native libraries or malloc arenas.
3. **For heap growth, diff histograms first.** They are cheap in space: `jcmd $PID GC.class_histogram` twice, an hour apart. This, like a dump, forces a full GC unless `-all` is given.
4. **Dump with intent.** `jcmd $PID GC.heap_dump -gz=1 /dumps/app.hprof.gz` pauses the application for the duration; take the instance out of rotation. Free disk must cover the live heap.
5. **Read by retained size.** In Eclipse MAT open the dominator tree, take the largest entry that is yours, and run *Path to GC Roots, excluding weak and soft references*. `byte[]` and `String` at the top of the histogram are never the answer; what holds them is.
6. **Compare two dumps** when one large structure might be a legitimate cache.

## Usual owners

Static maps without eviction, `ThreadLocal` values on pooled threads, listeners never unregistered, unbounded executor queues, ORM sessions kept open for a batch, and metrics labelled with user ids.

## Prepare before the next incident

- `-XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=/dumps` on a volume that outlives the container, plus `-XX:+ExitOnOutOfMemoryError`. The dump is written only for the first such error, and not for direct-buffer or native-thread failures.
- Keep the maximum heap at a level that leaves room for metaspace, threads and direct buffers. `MaxRAMPercentage` defaults to 25; 60 to 75 is a common starting point for a service, corrected by the NMT totals.
- `jcmd` must run as the same user as the JVM, and slim images may not include it.

## Pitfalls

- **Dumps contain secrets and personal data.** Restrict access, and delete them after the analysis.
- **MAT hides unreachable objects by default.** If the dump is much larger than the total shown, the issue is allocation rate and not a leak.
- **MAT itself needs heap**: raise `-Xmx` in `MemoryAnalyzer.ini`, or run `ParseHeapDump.sh` on a server and copy the index files.
- **Crossing about 32 GB of heap disables compressed references**, so data grows and a slightly bigger heap can hold less.

## Verify

- Plot used heap *after* full or mixed collections, not the raw sawtooth. The post-GC floor is flat over several times the previous time to failure.
- Repeat the scenario that leaked, dump again, and confirm the suspect's retained size is stable.
- Force an `OutOfMemoryError` in staging. The dump file lands on the volume and the pod restarts.

## References

- [Oracle troubleshooting guide: memory leaks](https://docs.oracle.com/en/java/javase/21/troubleshoot/troubleshooting-memory-leaks.html)
- [Native Memory Tracking](https://docs.oracle.com/en/java/javase/21/vm/native-memory-tracking.html)
- [jcmd command reference](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jcmd.html)
- [Eclipse Memory Analyzer documentation](https://help.eclipse.org/latest/topic/org.eclipse.mat.ui.help/welcome.html)
