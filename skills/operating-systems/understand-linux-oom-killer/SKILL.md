---
name: understand-linux-oom-killer
description: Read a Linux OOM killer report, separate a cgroup limit from host exhaustion, explain why that victim was chosen, and set protection and limits accordingly. Use when a process vanishes with exit code 137, dmesg says "invoked oom-killer" or "Memory cgroup out of memory", or the kernel kills with gigabytes apparently free. Not for tuning pod requests; see diagnose-kubernetes-memory-pressure.
license: MIT
metadata:
  subcategory: linux
  technologies: linux, cgroups, systemd
  stage: debug
  level: mid
  environment: linux
  tools: journalctl, dmesg, systemd-cgtop
  outputs: annotated oom report, cause classification, limit and score changes
  related: diagnose-kubernetes-memory-pressure, understand-virtual-memory-and-rss, isolate-processes-with-namespaces-and-cgroups, diagnose-unexplained-memory-growth, tune-linux-kernel-parameters
  version: '1.0'
  provenance: original
---

# Understand the Linux OOM killer

End state: you can say which limit was hit, what consumed the memory (often not the process killed), and which control prevents a repeat.

## Workflow

1. **Confirm it was the kernel.** `journalctl -k -g 'oom-kill|Out of memory|Killed process'`. Exit code 137 only means SIGKILL. With no kernel line, suspect `systemd-oomd` (`journalctl -u systemd-oomd`), earlyoom, a kubelet eviction, or a supervisor's stop timeout.
2. **Read `constraint=`** in the `oom-kill:` line.

   | Value | Meaning |
   |---|---|
   | `CONSTRAINT_MEMCG` | A cgroup reached `memory.max`; `oom_memcg=` names it. Host memory is irrelevant |
   | `CONSTRAINT_NONE` | The whole machine ran out |
   | `CONSTRAINT_CPUSET`, `CONSTRAINT_MEMORY_POLICY` | The allowed NUMA nodes ran out while others had free memory |

3. **Separate trigger from victim.** "X invoked oom-killer" names whoever asked for the page that failed. "Killed process Y" is the choice. Neither is necessarily the leak.
4. **Check `order=`.** `order=0` is genuine shortage. A higher order with free memory in the `Mem-Info` block is fragmentation. Requests above order 3 do not invoke the killer at all; they just fail.
5. **Total the task table in pages**, not kilobytes: multiply `rss` by 4 on 4 KiB systems. Ignore `total_vm`. If the sum is far below RAM, look at `shmem`, `slab_unreclaimable` and hugepages in the same report.
6. **Fix the consumer first**, then limits, then scores.

## Decisions

- **How the victim is scored**: resident memory plus swap plus page tables, plus `oom_score_adj` thousandths of the total. So `+500` adds half the machine's memory to the score. `-1000` exempts the process.
- **Protect one critical daemon** with `OOMScoreAdjust=-900` in its unit. It is inherited, so reset it for the workers it forks, or a leaking child becomes unkillable too.
- **Kill a multi-process service as a unit** using `memory.oom.group=1` (systemd `OOMPolicy=kill`). Otherwise losing one worker can leave a deadlocked parent that health checks still see.
- **Throttle before killing**: `MemoryHigh=` slows the group and forces reclaim but never kills. Set it slightly under `MemoryMax=`. Alone, it can leave a service crawling indefinitely.
- **`vm.overcommit_memory=2`** makes `malloc` fail instead. Choose it only if the software handles that; many runtimes that reserve big address ranges will not start.

## Pitfalls

- **tmpfs counts, and killing does not free it.** Files in `/dev/shm` or an `emptyDir` with `medium: Memory` belong to the cgroup until deleted, so processes are killed one after another without relief.
- **Page cache inside a limit is reclaimable**, so usage near `memory.max` is normal. Watch `memory.events` and PSI (`memory.pressure`), not the usage percentage.
- **The heap limit equals the container limit.** Thread stacks, code cache and direct buffers live outside the heap.
- **A host without swap** often livelocks for minutes evicting program text before the killer runs. The symptom is high disk reads and an unresponsive SSH, then the kill.
- **`panic_on_oom=1`** ignores cgroup OOMs; it only reacts to global ones.

## Verify

- Reproduce in a sandbox: `systemd-run --scope -p MemoryMax=200M -p MemorySwapMax=0 tail /dev/zero`, and read the resulting report.
- After the fix, `oom_kill` in the service's `memory.events` remains constant through a peak-load period.
- `cat /proc/PID/oom_score` ranks your protected daemon below its expendable neighbours.
- An alert fires on `memory.events` changes, not only on process restarts.

## References

- [Out of memory handling in cgroup v2](https://docs.kernel.org/admin-guide/cgroup-v2.html#memory)
- [proc_pid_oom_score_adj(5)](https://man7.org/linux/man-pages/man5/proc_pid_oom_score_adj.5.html)
- [vm sysctls: overcommit and oom settings](https://docs.kernel.org/admin-guide/sysctl/vm.html#overcommit-memory)
