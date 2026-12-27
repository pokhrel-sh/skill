---
name: diagnose-kubernetes-memory-pressure
description: 'Tell apart container OOM kills, node-level OOM and kubelet eviction, then find which pod or setting caused it. Use when pods show OOMKilled or Evicted, a node reports MemoryPressure, "The node was low on resource: memory" appears, or healthy pods die because of a neighbour. Not for choosing initial sizes; see set-kubernetes-requests-and-limits.'
license: MIT
metadata:
  subcategory: kubernetes
  technologies: kubernetes, linux, prometheus
  stage: debug
  level: senior
  environment: kubernetes
  tools: kubectl, promql
  outputs: classification of the kill, responsible workload, corrected limits or node reservations
  related: set-kubernetes-requests-and-limits, understand-linux-oom-killer, diagnose-unexplained-memory-growth, profile-heap-growth, debug-kubernetes-pod-failures
  version: '1.0'
  provenance: original
---

# Diagnose Kubernetes memory pressure

End state: you know which of three mechanisms killed the pod, which consumer caused it, and the fix addresses that consumer rather than the victim.

## Workflow

1. **Classify the kill first.** The three cases have different culprits.

   | Evidence | Mechanism | Who is at fault |
   |---|---|---|
   | `lastState.terminated.reason: OOMKilled`, node healthy | Container reached its own `memory.max` | This container |
   | Pod phase `Failed`, reason `Evicted` | Kubelet eviction below `memory.available` | Pods furthest above their *requests* |
   | Exit 137 without a container limit hit, kernel log says `global_oom` or `CONSTRAINT_NONE` | Node ran out before the kubelet reacted | Overcommit, or non-pod processes |

   ```bash
   kubectl get pod "$POD" -o json | jq '.status.containerStatuses[] | {name, restartCount, last: .lastState.terminated}'
   kubectl get events -A --field-selector reason=Evicted --sort-by=.lastTimestamp
   kubectl debug node/"$NODE" -it --profile=sysadmin --image=busybox -- chroot /host dmesg -T
   ```

   Events are kept for one hour by default, so collect them early.
2. **Compare usage with requests across the node**, not with limits. Sum `container_memory_working_set_bytes` by pod and subtract requests. The top entries are who eviction selects, and usually who caused it.
3. **Check what is not a pod**: container runtime, kubelet, log agents, systemd units. If the pod total is far below node usage, `systemReserved` and `kubeReserved` are too small.
4. **For a container OOM, separate heap from the rest.** Read `memory.stat` in its cgroup: `anon` is heap and stacks, `file` is page cache, `shmem` includes memory-backed `emptyDir`, `slab` is kernel objects.
5. **Look at pressure, not only at levels.** From Kubernetes 1.34 the kubelet exposes PSI by default, for example `container_pressure_memory_stalled_seconds_total`. Rising stall time before the kill means reclaim thrash.
6. **Fix at the right layer**: leak or cache bound in the application, realistic requests on the noisy neighbour, or larger node reservations.

## Decisions

- *Single spike above the limit*: bound concurrency or batch size before raising the limit.
- *Slow linear growth*: a leak. A higher limit only moves the time of failure; take a heap profile.
- *Eviction of low-request pods*: raise their requests to real usage. Limits are irrelevant to eviction order.
- *Node-wide OOM with sane requests*: raise `systemReserved`, or set `evictionHard` higher than the 100Mi default, which is too late on large nodes with bursty allocation.

## Pitfalls

- **Custom `evictionHard` drops the other defaults.** Setting only `memory.available` sets the disk and inode thresholds to zero, unless `mergeDefaultEvictionSettings: true` is present.
- **Working set includes active page cache.** A database or a process that reads big files can sit near its limit and be fine. Watch `container_memory_rss` beside it.
- **On cgroup v2 the whole container dies.** Since Kubernetes 1.28 an OOM kills every process in the container's cgroup, not just the largest child, so prefork servers lose all workers. From 1.32 the kubelet option `singleProcessOOMKill: true` restores the old behaviour.
- **A files-in-memory volume counts against the containers that write it.** An `emptyDir` with `medium: Memory` and no `sizeLimit` looks like an application leak.
- **Evicted pods are left as `Failed` objects.** They hold no memory, and deleting them does not relieve the node.
- **Memory QoS throttling** (`memory.high`) appears only if somebody set `memoryThrottlingFactor` on the kubelet. It shows as latency without kills.

## Verify

- Reproduce the load in a test namespace. The offending container is now the one that gets killed, or nothing is.
- `kubectl describe node "$NODE"` keeps `MemoryPressure=False` through a complete peak period.
- `increase(container_oom_events_total[7d])` is zero for the workload.
- Alert on `working_set / limit` above 0.9 for 10 minutes, and on evictions as a separate signal.

## References

- [Node-pressure eviction](https://kubernetes.io/docs/concepts/scheduling-eviction/node-pressure-eviction/)
- [Reserve compute resources for system daemons](https://kubernetes.io/docs/tasks/administer-cluster/reserve-compute-resources/)
- [Kernel cgroup v2 memory controller](https://docs.kernel.org/admin-guide/cgroup-v2.html#memory)
