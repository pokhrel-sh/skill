---
name: diagnose-unexplained-memory-growth
description: Determine whether rising process or container memory is a heap leak, native allocation, allocator fragmentation, page cache or normal warm-up, then find the owner. Use when RSS climbs but the heap looks flat, a pod is OOMKilled below its heap limit, memory never drops after a spike, or a service needs nightly restarts. Not for node evictions; see diagnose-kubernetes-memory-pressure.
license: MIT
metadata:
  subcategory: diagnosis
  technologies: linux, jvm, go, python, nodejs
  stage: debug
  level: senior
  environment: linux, containers
  tools: smaps, bcc memleak, runtime heap profiler
  outputs: memory classification, owning allocation site, before and after curves
  related: understand-virtual-memory-and-rss, diagnose-kubernetes-memory-pressure, understand-linux-oom-killer, diagnose-jvm-memory-with-heap-dumps, find-nodejs-memory-leaks
  version: '1.0'
  provenance: original
---

# Diagnose unexplained memory growth

End state: growth attributed to one category with numbers that add up to the total, then to an allocation site or setting, then a flat curve under the same load.

## Workflow

1. **Classify before profiling.** Take two snapshots an hour apart, and see which line moved.

   ```bash
   grep -E 'Rss|Pss_Anon|Pss_File|Pss_Shmem|Swap' "/proc/$PID/smaps_rollup"
   grep -E '^(anon|file|shmem|slab|sock|kernel_stack) ' /sys/fs/cgroup/memory.stat
   cat /sys/fs/cgroup/memory.current /sys/fs/cgroup/memory.events
   ```

2. **Follow the category**

   | Growing | Meaning | Next |
   |---|---|---|
   | `file` | Page cache, reclaimable | Usually harmless. `container_memory_working_set_bytes` subtracts only *inactive* file pages, so active cache still looks like growth |
   | `shmem` | tmpfs, including `emptyDir` with `medium: Memory`, or shared memory | List `/dev/shm` and the mounts |
   | `slab` | Kernel objects, often dentries from touching millions of files | Look for temporary-file churn |
   | `anon`, runtime heap also up | Managed leak | Heap snapshots, compare two |
   | `anon`, runtime heap flat | Native memory, threads, fragmentation | Step 4 |

3. **Managed heap: diff two profiles, do not read one.** Take the first after warm-up and a second at least twice the memory later, both after a full collection. Sort by growth in *retained* size.
4. **Native: check the usual suspects in order**
   - thread count (`grep Threads /proc/$PID/status`), each with a stack
   - runtime off-heap accounting: start the JVM with `-XX:NativeMemoryTracking=summary`, then `jcmd $PID VM.native_memory baseline` and later `summary.diff`
   - glibc arenas: up to 8 per core on 64-bit systems, so many-threaded programs on large hosts hoard freed memory. Try `MALLOC_ARENA_MAX=2` on one instance, or another allocator such as jemalloc
   - native libraries (image codecs, compression, database drivers): trace unfreed allocations with `memleak-bpfcc -p $PID 30`
5. **Relate the slope to a driver.** Plot memory against requests, connections, distinct tenants and uptime. A leak per connection and one per request look alike over time but not against those axes.
6. **Contain it meanwhile**: scheduled rolling restart with jitter, plus an alert on projected hours until the limit.

## Pitfalls

- **High plateau is not a leak.** Runtimes and allocators keep freed memory for reuse. Growth that flattens under constant load is warm-up; confirm over at least a day and one traffic cycle.
- **Caches without a bound** are the most frequent "leak". Look for maps keyed by user, URL or error message, metrics registries with dynamic labels, and memoisation decorators on methods.
- **Heap limit equal to container limit** leaves nothing for stacks, buffers and code. The kill arrives with a healthy heap. Leave perhaps 25% as a starting margin.
- **Heap dumps can kill the process** or fill the disk: the JVM pauses and the file is as big as the live heap. Remove the instance from traffic first.
- **`free` inside a container** reports the host.

## Verify

- Replay equal load before and after the fix for the same time; the slope difference is visible, not merely a lower starting point.
- Categories in `memory.stat` sum to about `memory.current`, so nothing remains unexplained.
- `oom_kill` in `memory.events` stays constant for a week with the scheduled restarts switched off.

## References

- [Linux cgroup v2: memory controller](https://docs.kernel.org/admin-guide/cgroup-v2.html)
- [proc_pid_smaps(5)](https://man7.org/linux/man-pages/man5/proc_pid_smaps.5.html)
- [mallopt(3): M_ARENA_MAX](https://man7.org/linux/man-pages/man3/mallopt.3.html)
