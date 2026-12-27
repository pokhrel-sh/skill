---
name: diagnose-high-cpu-in-production
description: Find what burns CPU on a live host or container, separating user code, garbage collection, kernel time, steal and cgroup throttling, with low-overhead tools. Use when CPU is pinned at 100%, load average is high but CPU looks idle, a pod is slow with CPU under its limit, or one core is saturated while others rest. Not for optimising a known hot function; see profile-cpu-with-flame-graphs.
license: MIT
metadata:
  subcategory: diagnosis
  technologies: linux, jvm, go, python, kubernetes
  stage: debug
  level: mid
  environment: linux, containers
  tools: mpstat, pidstat, perf, runtime profiler
  outputs: cpu time breakdown, responsible stack, mitigation and fix
  related: profile-cpu-with-flame-graphs, set-kubernetes-requests-and-limits, diagnose-latency-spikes, profile-off-cpu-waits, trace-kernel-with-ftrace-and-perf
  version: '1.0'
  provenance: original
---

# Diagnose high CPU in production

End state: a named function or condition accounts for the excess CPU, evidence was captured before any restart, and CPU per request is back at its earlier value.

## Workflow

1. **Split the time by kind.** `mpstat -P ALL 1 5`, then read across:

   | Dominant | Meaning | Next |
   |---|---|---|
   | `%usr` on all cores | Application code or GC | Step 3 |
   | `%usr` at 100% on a single core | Single-threaded bottleneck, busy loop, one hot partition | Thread view |
   | `%sys` | Syscall storm, page faults, lock contention in the kernel | `perf top`, `strace -c -p $PID` for a few seconds |
   | `%soft` on one core | Network interrupts not spread | Receive queue and RPS settings |
   | `%steal` | Hypervisor took the time | Move instance; not your code |
   | `%iowait`, or high load with idle CPU | Tasks blocked in state D count towards load average | Storage, not CPU |

2. **In a container check throttling first.** Average usage may be 40% while every request is stalled, because the quota is consumed in the first part of each 100 ms period.

   ```bash
   grep -E 'nr_periods|nr_throttled|throttled_usec' /sys/fs/cgroup/cpu.stat
   ```

   More than a few percent of periods throttled is worth fixing: raise or remove the limit, or reduce the thread count. Runtimes that size pools from host cores make it worse; Go respects the cgroup limit only from 1.25.
3. **Name the thread.** `pidstat -u -t -p $PID 1 5`. On the JVM convert the ID with `printf '%x\n' $TID` and find that `nid` in the output of `jstack $PID`. Threads called `GC Thread` or `G1 Conc` mean the issue is memory.
4. **Sample stacks for 30 seconds.**

   ```bash
   sudo perf record -F 99 -g -p "$PID" -- sleep 30
   sudo perf report --stdio --no-children | head -60
   ```

   Runtime-native choices give better symbols: `py-spy record -p $PID -o cpu.svg`, Go's `/debug/pprof/profile?seconds=30`, async-profiler or JFR for the JVM.
5. **Normalise by work.** Divide CPU seconds by requests. If that ratio is unchanged, traffic grew and the answer is capacity. If it jumped, diff the profile against a healthy instance or the previous version.
6. **Mitigate** by draining the instance (keep it for study), rolling back, disabling the feature, or blocking the triggering input.

## Causes that recur

- Regular expression with nested quantifiers on a crafted or long input
- Log level left at DEBUG, or serialising large objects for a log line that is then discarded
- Retry or poll loop with no sleep after an error
- Serialising a payload which grew with the data
- Certificate handshakes for every request once connection reuse broke
- Cache hit rate fell, so everything is recomputed

## Pitfalls

- **Restarting first** destroys the only evidence. A 30-second profile costs little; take it.
- **`top` percentages** are per core: 400% on 16 cores is a quarter of the machine.
- **Truncated or `[unknown]` stacks** come from omitted frame pointers. Use `--call-graph dwarf`, or on the JVM `-XX:+PreserveFramePointer`.
- **`perf` refused in containers.** It needs elevated capability or a permissive `kernel.perf_event_paranoid`; run it on the node against the host PID.
- **Attaching `strace` to a busy process** can slow it many times over. Limit to seconds, or use `perf trace`.

## Verify

- CPU per request matches the baseline at equal traffic, not just overall CPU at a quieter hour.
- A repeated profile no longer shows the culprit among the top frames.
- Throttled share, `rate(container_cpu_cfs_throttled_periods_total[5m]) / rate(container_cpu_cfs_periods_total[5m])`, is close to zero at peak.
- A regression test feeds the input that triggered it and asserts a time bound.

## References

- [Linux CFS bandwidth control](https://docs.kernel.org/scheduler/sched-bwc.html)
- [pidstat(1)](https://man7.org/linux/man-pages/man1/pidstat.1.html)
- [Brendan Gregg: the USE method](https://www.brendangregg.com/usemethod.html)
