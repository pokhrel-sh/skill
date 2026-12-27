---
name: run-stateful-workloads-on-kubernetes
description: Run databases, queues and other stateful systems on Kubernetes with StatefulSets or an operator, covering storage, upgrades, node loss and volume growth. Use when a StatefulSet rollout is stuck after a bad image, a pod stays Terminating on a dead node, PVCs need resizing, or deciding whether to run a database in the cluster at all.
license: MIT
metadata:
  subcategory: kubernetes
  technologies: kubernetes
  stage: operate
  level: senior
  environment: kubernetes
  tools: kubectl
  outputs: StatefulSet or operator configuration, storage and disruption policy, tested recovery steps
  related: write-kubernetes-operators, verify-backups-by-restoring, fail-over-database-replicas, configure-kubernetes-probes-and-shutdown, operate-rds-and-aurora
  version: '1.0'
  provenance: original
---

# Run stateful workloads on Kubernetes

End state: losing a pod, a node or a zone has a known, rehearsed outcome, and nobody can delete the data by deleting a workload.

## Decisions

| Situation | Choose |
|---|---|
| A managed service meets your needs | The managed service. You keep only client-side concerns |
| Replicated database or broker with a mature operator | The operator; failover and backup logic are its reason to exist |
| Single-replica internal tool | StatefulSet with one replica, and accepted downtime during node loss |
| Replication implemented by yourself in init scripts | Stop. A StatefulSet gives identity and storage, not leader election or fencing |

## Workflow

1. **Choose the StorageClass on purpose.** Use `volumeBindingMode: WaitForFirstConsumer`, so the volume is created in the zone where the pod can run, plus `allowVolumeExpansion: true` and `reclaimPolicy: Retain` for data you cannot recreate.
2. **Spread replicas** with a zone topology constraint and required host anti-affinity. Zonal disks cannot move, so a pod whose zone is down stays `Pending`.
3. **Use `ReadWriteOncePod`** when the CSI driver supports it. `ReadWriteOnce` limits a volume to one *node*, so two pods on that node can both mount it.
4. **Protect quorum with a PodDisruptionBudget** of `maxUnavailable: 1`.
5. **Set the claim retention policy explicitly.** `whenDeleted` and `whenScaled` default to `Retain`. Setting `whenScaled: Delete` destroys the volume at scale-in.
6. **Stage upgrades** by setting `rollingUpdate.partition` to the highest ordinal, updating the image, checking that replica, then lowering the partition. Find out which pod is the leader first: ordinals update from highest to lowest regardless of role.
7. **Rehearse node loss** before going live.

## Recovery procedures

- **Rollout stuck on a broken pod.** Under `OrderedReady`, reverting the template is not enough, because the controller waits for the broken pod to become Ready first. Revert, then delete the broken pod.
- **Node is dead and the pod is stuck `Terminating`.** Kubernetes does not start a replacement, since the old one may still be writing. Confirm that the machine is powered off, then `kubectl taint nodes "$NODE" node.kubernetes.io/out-of-service=nodeshutdown:NoExecute`. This detaches volumes at once. Remove the taint after recovery.
- **Volumes must grow.** `volumeClaimTemplates` cannot be edited. Patch each PVC's `spec.resources.requests.storage`, wait for the resize, then `kubectl delete sts NAME --cascade=orphan` and re-apply with the new size, so that future replicas match. Volumes never shrink.

## Pitfalls

- **`podManagementPolicy: Parallel` affects scaling, not ordinary updates.** For faster updates use `rollingUpdate.maxUnavailable`. Its availability changed between releases: off by default from 1.35.4 to 1.36, on by default from 1.37.
- **Peers cannot find each other during bootstrap** because DNS lists only ready pods. Set `publishNotReadyAddresses: true` on the headless Service used for peer discovery.
- **Recursive ownership changes on large volumes** delay start by many minutes. Set `fsGroupChangePolicy: OnRootMismatch`.
- **Memory limits and page cache.** Databases that rely on the page cache slow down badly when the limit covers only their own buffers.
- **A volume snapshot is crash-consistent at best** and usually lives in the same account and region. It does not replace a backup that you have restored.

## Verify

- Write continuously, then power off a node holding the leader. Record time to recovery and compare acknowledged writes with what is stored.
- Drain two nodes at once. The second drain waits for the budget.
- Restore the latest backup into an empty namespace and run a consistency check.
- Delete and recreate the StatefulSet in staging. It attaches to the same claims.

## References

- [StatefulSets](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/)
- [Non-graceful node shutdown](https://kubernetes.io/docs/concepts/cluster-administration/node-shutdown/)
- [Expanding persistent volume claims](https://kubernetes.io/docs/concepts/storage/persistent-volumes/#expanding-persistent-volumes-claims)
