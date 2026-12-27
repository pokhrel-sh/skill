---
name: design-high-availability-topology
description: Work out redundancy, quorum placement and failover for a target availability, using dependency arithmetic and failure-domain analysis. Use when asked for 99.9 or 99.99 percent, when a "redundant" system went down with one zone, node or certificate, when choosing between two and three zones, or when placing replicas in Kubernetes. Not for several writing regions; see design-multi-region-active-active.
license: MIT
metadata:
  subcategory: scale
  technologies: kubernetes, load-balancer, postgresql, etcd
  stage: design
  level: senior
  environment: cloud or datacenter
  tools: kubectl, spreadsheet
  outputs: availability budget, failure-domain map, replica placement, failover test list
  related: design-multi-region-active-active, define-slis-and-slos, fail-over-database-replicas, configure-kubernetes-probes-and-shutdown, run-chaos-experiments
  version: '1.0'
  provenance: original
---

# Design a high-availability topology

End state: an availability budget that adds up from components, no shared failure domain under redundant parts, and failover that works without creating new resources.

## Workflow

1. **Translate the target into minutes.** Over 30 days: 99.9% is 43 minutes, 99.95% is 22, 99.99% is 4.3. Below about 20 minutes, no step may wait for a human, because paging and logging in uses the budget.
2. **Multiply the hard dependencies.** Six in series at 99.95% give 99.7%, about 130 minutes a month, before your own mistakes. Reach the target by making dependencies soft (cached, queued, optional), not by buying better ones.
3. **Do not trust the parallel formula blindly.** Two copies at 99% give 99.99% only if they fail independently. Copies share deploys, configuration, certificates, DNS, quota and the poison request. Subtract those as serial components.
4. **Map failure domains** for every pair of replicas: node, rack, zone, cluster, account, software version, credential expiry date. Any row on which both have the same value is a single point.
5. **Choose the zone count by the most demanding part.** Majority systems (etcd, consensus databases) need three failure domains: with two, losing the zone that holds the majority stops everything. If only two sites exist, put a small witness in a third place.
6. **Provision for a lost zone in advance.** To survive one of three zones, run 150% of peak need, or 50% per zone. With two zones it is 200%. Launching instances during a zone failure relies on the control plane that is under stress.
7. **Define failover for each stateful part**: who detects, how long, what is lost, and how the old primary is fenced off.

## Placement in Kubernetes

```yaml
topologySpreadConstraints:
  - maxSkew: 1
    topologyKey: topology.kubernetes.io/zone
    whenUnsatisfiable: DoNotSchedule
    labelSelector:
      matchLabels: { app: checkout }
```

- Constraints act only at scheduling time. After a zone returns, pods stay where they were until something recreates them.
- `DoNotSchedule` can leave replacement pods pending when a zone is gone; `ScheduleAnyway` prefers capacity over balance. Choose on purpose.
- During a rolling update old and new pods are counted together, so the result can be skewed. Adding `pod-template-hash` to `matchLabelKeys` counts each revision separately.
- Zonal volumes pin a pod to its zone. A StatefulSet replica cannot move with its disk.
- A PodDisruptionBudget covers voluntary evictions only, and one with no allowed disruptions blocks node upgrades.

## Pitfalls

- **Deep health checks.** If every instance's check queries the shared database, a short database fault removes all instances at once. Check local ability to serve, and let the balancer fail open when all are unhealthy.
- **Failover that flaps.** Automatic promotion on a three-second blip costs more downtime than waiting. Require several failed probes from more than one viewpoint.
- **Clients that hold on**: connection pools and cached DNS keep using the dead primary for minutes. Test failover from the client's side.
- **Standby never used.** Expired password, small disk, missing index. Swap roles regularly.
- **Synchronous replication with a single standby** makes that standby a hard dependency for writes.

## Verify

- Cut off one zone during peak: error budget used stays within plan and no pod waits for new nodes.
- Kill the primary database and measure the time from the client's first error to its first success.
- Compare the last year's incidents with the map. If most came from deploys and configuration, spend on canaries rather than replicas.

## References

- [Static stability using Availability Zones, Amazon Builders' Library](https://aws.amazon.com/builders-library/static-stability-using-availability-zones/)
- [Kubernetes topology spread constraints](https://kubernetes.io/docs/concepts/scheduling-eviction/topology-spread-constraints/)
- [etcd FAQ: cluster size and failure tolerance](https://etcd.io/docs/v3.6/faq/)
- [AWS Well-Architected: availability](https://docs.aws.amazon.com/wellarchitected/latest/reliability-pillar/availability.html)
