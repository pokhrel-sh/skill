---
name: set-kubernetes-requests-and-limits
description: Choose CPU and memory requests and limits from observed usage, runtime behaviour and QoS class, then roll them out safely. Use when pods are throttled at low CPU, nodes look full but idle, workloads are OOMKilled after a change, or a ResourceQuota rejects pods without requests. Not for investigating an ongoing OOM or eviction; see diagnose-kubernetes-memory-pressure.
license: MIT
metadata:
  subcategory: kubernetes
  technologies: kubernetes, prometheus
  stage: optimize
  level: mid
  environment: kubernetes
  tools: kubectl, promql
  outputs: per-container requests and limits, LimitRange defaults, before and after metrics
  related: diagnose-kubernetes-memory-pressure, autoscale-kubernetes-workloads-and-nodes, reduce-cloud-costs-systematically, forecast-service-capacity, write-promql-queries
  version: '1.0'
  provenance: original
---

# Set Kubernetes requests and limits

End state: requests describe what the workload needs under normal peak, limits stop runaway memory without causing latency, and both come from data that can be collected again.

## Discover

Query at least two weeks, including the weekly peak, per container rather than per pod:

```promql
quantile_over_time(0.95, rate(container_cpu_usage_seconds_total{namespace="shop",container="api"}[5m])[14d:5m])
max_over_time(container_memory_working_set_bytes{namespace="shop",container="api"}[14d])
sum by (pod) (rate(container_cpu_cfs_throttled_periods_total{container="api"}[5m]))
  / sum by (pod) (rate(container_cpu_cfs_periods_total{container="api"}[5m]))
```

Also record the memory peak during start-up, which for JVM and Python services is often the highest point.

## Workflow

1. **Set the memory request to the observed peak plus a margin**, starting at 15 to 25 percent, and set the limit equal to it for critical services. Memory cannot be taken back gently, so a limit above the request is a promise the node may be unable to keep.
2. **Set the CPU request near the 95th percentile.** It is a scheduling reservation and also the share the container gets when the node is contended.
3. **Decide on a CPU limit** using the table.
4. **Tell the runtime.** The JVM uses 25% of the memory limit for heap by default, so set `-XX:MaxRAMPercentage`. Go needs `GOMEMLIMIT`; since Go 1.25 it derives `GOMAXPROCS` from the CPU limit, while older versions start one thread per host core.
5. **Add a `LimitRange`** with namespace defaults and a `ResourceQuota` on `requests.*`. A quota without the defaults rejects every pod that omits requests.
6. **Roll out one workload at a time.** Changing the pod template restarts pods. For a live experiment on Kubernetes 1.35 or later, resize in place:

   ```bash
   kubectl patch pod "$POD" --subresource resize --patch \
     '{"spec":{"containers":[{"name":"api","resources":{"requests":{"cpu":"800m"}}}]}}'
   ```

## Decisions

| Workload | CPU limit |
|---|---|
| Latency-sensitive service on nodes where everyone sets requests | None. Requests already guarantee its share |
| Batch, multi-tenant or untrusted | Set one, so that neighbours are predictable |
| Needs whole cores under the static CPU manager policy | Integer CPU, request equal to limit |
| Runtime sizes its thread pools from the limit | Set one, or configure the thread count explicitly |

## Pitfalls

- **Throttling at 20% average CPU is normal arithmetic.** Quota is enforced per 100 ms: eight threads under a 1-CPU limit use it up in 12.5 ms and then sleep. Averages hide this; the throttled-periods ratio shows it.
- **A limit without a request sets the request to the same value**, so adding "just a limit" can make pods unschedulable.
- **In-place resize cannot change the QoS class**, and lowering a memory limit below current use is skipped, not forced.
- **Init containers count by maximum, native sidecars by sum.** One init container asking for 4 GiB reserves 4 GiB for the pod's whole life.
- **`kubectl top` is a short average.** It cannot show the spike that triggers an OOM kill.
- **HPA percentages are relative to requests.** Halving the CPU request doubles the reported utilisation and triggers scale-out, so change both together.

## Verify

- `kubectl get pod "$POD" -o jsonpath='{.status.qosClass}'` returns the class you intended.
- For one full weekly cycle: zero OOM kills, a throttled ratio under your threshold (start at 5% for latency-sensitive services) and unchanged p99 latency.
- Compare allocated with used: `kubectl describe node` "Allocated resources" against real usage. The gap should shrink without new evictions.

## References

- [Resource management for pods and containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/)
- [Resize container resources in place](https://kubernetes.io/docs/tasks/configure-pod-container/resize-container-resources/)
- [Pod quality of service classes](https://kubernetes.io/docs/concepts/workloads/pods/pod-qos/)
