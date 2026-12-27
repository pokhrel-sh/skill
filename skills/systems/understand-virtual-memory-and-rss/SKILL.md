---
name: understand-virtual-memory-and-rss
description: Explain what a process or container memory number really counts (VSZ, RSS, PSS, page cache, cgroup usage, macOS footprint) and attribute it to mappings. Use when top, ps, Kubernetes and a heap profiler disagree, VSZ shows terabytes, containers sharing memory look double-counted, or a pod nears its limit with a small heap. Not for kill analysis; see understand-linux-oom-killer.
license: MIT
metadata:
  subcategory: memory
  technologies: linux, macos, cgroups
  stage: discover
  level: mid
  environment: linux
  tools: smaps, pmap, vmmap
  outputs: memory attribution table
  related: understand-linux-oom-killer, reduce-memory-footprint, diagnose-heap-fragmentation, profile-heap-growth, use-memory-mapped-files-safely
  version: '1.0'
  provenance: original
---

# Understand virtual memory and RSS

End state: every number in the disagreement is named, and the process's memory is attributed to heap, stacks, files, shared memory and page cache.

## Decisions

| Question | Number to use |
|---|---|
| What would be freed if this process exited? | USS: `Private_Clean + Private_Dirty` |
| Fair share across processes that share pages | PSS |
| Will the container hit its limit? | cgroup `memory.current` minus reclaimable file pages |
| Is there a leak? | `Pss_Anon` or `Private_Dirty` over time, plus swap |
| Largest it has ever been | `VmHWM` in `/proc/PID/status`; cgroup v2 `memory.peak` |
| macOS equivalent | `footprint PID`, which matches Activity Monitor |

VSZ answers almost nothing. Sanitizers, Go, the JVM and guard regions reserve address space they never touch, so terabytes are normal.

## Workflow

1. Take the exact summary. `RSS` in `ps` and `VmRSS` come from per-task counters that are batched and approximate, so use:

   ```bash
   grep -E 'Rss|Pss|Private|Swap|LazyFree|AnonHuge' /proc/$PID/smaps_rollup
   ```

   `smaps_rollup` exists since Linux 4.14. Reading it takes the process's mmap lock, so avoid polling it every second on a process with many mappings.

2. Attribute by mapping, largest dirty first: `pmap -X $PID | sort -k7 -n | tail` (check the header for the column order in your version). Classify:
   - `[heap]` and unnamed anonymous regions: malloc, language runtimes
   - 8 MiB regions beside a guard page: thread stacks, resident only as deep as they were used
   - `.so` and executable text: shared and clean, cheap
   - `/dev/shm`, `memfd:` and `SYSV`: shared memory, charged to whoever touched it first

3. For containers read the cgroup, not the process:

   ```bash
   cat /sys/fs/cgroup/memory.current
   grep -E '^(anon|file|shmem|slab|sock|inactive_file|kernel_stack|pagetables) ' /sys/fs/cgroup/memory.stat
   ```

   Kubernetes' working set is usage minus `inactive_file`. Recently read files sit on the *active* list and are still counted, so a pod that scans files looks fuller than its heap.

4. Reconcile: anon + shmem + kernel (slab, stacks, page tables, sockets) + file should come close to `memory.current`. Whatever term dominates the gap to the heap profile is the answer.
5. On macOS run `vmmap --summary PID`. Compressed and swapped pages count toward footprint but not RSS, so a leaking idle process can show falling RSS.

## Pitfalls

- Summing RSS over a pre-forked server counts every shared page once per worker. Sum PSS.
- Copy-on-write makes memory grow after `fork` with no allocation: reference counts or GC mark bits dirty shared pages.
- `MADV_FREE` pages remain in RSS until reclaim, so a runtime that uses it looks as if it never frees. They show as `LazyFree`.
- Files written to tmpfs or an `emptyDir` with `medium: Memory` are charged to the pod as `shmem` and cannot be dropped like cache.
- Page tables are invisible in RSS. A large shared mapping touched by hundreds of processes can cost gigabytes in `VmPTE`.
- `free` memory near zero on a host is healthy; look at `available`.

## Verify

- Predict, then test: allocate and touch 100 MiB in a small program and check which counters move. `malloc` alone moves only VSZ.
- Your table's sum lands within a few percent of the cgroup or footprint total. A larger remainder means a category is missing.
- For a suspected page-cache effect, write to cgroup v2 `memory.reclaim` (Linux 5.19) in staging: cache shrinks and the anonymous part stays.

## References

- [proc_pid_smaps(5)](https://man7.org/linux/man-pages/man5/proc_pid_smaps.5.html)
- [cgroup v2 memory controller](https://docs.kernel.org/admin-guide/cgroup-v2.html#memory)
- [Kubernetes: node-pressure eviction signals](https://kubernetes.io/docs/concepts/scheduling-eviction/node-pressure-eviction/)
