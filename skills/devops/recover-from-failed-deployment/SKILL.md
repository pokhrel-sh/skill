---
name: recover-from-failed-deployment
description: Restore service when a deployment is failing right now, choosing between pause, rollback and roll-forward and handling stuck Helm, Argo CD or Kubernetes rollouts. Use when a release caused errors, "exceeded its progress deadline" appears, a migration failed halfway, or rollout undo did not fix it. Not for preparing beforehand; see plan-deployment-rollbacks.
license: MIT
metadata:
  subcategory: delivery
  technologies: kubernetes, helm, argo-cd
  stage: operate
  level: mid
  environment: kubernetes
  tools: kubectl, helm, argocd
  outputs: restored service, timeline, follow-up actions
  related: plan-deployment-rollbacks, command-production-incidents, debug-kubernetes-pod-failures, operate-argo-cd-applications, write-blameless-postmortems
  version: '1.0'
  provenance: original
---

# Recover from a failed deployment

End state: users are served by a known-good version, automation cannot bring the bad one back, and the evidence is saved.

## Workflow

1. **Freeze.** Stop anything that could deploy again: hold the pipeline, pause the rollout (`kubectl rollout pause deployment/NAME`), and announce it. A second deployment during recovery is the most common way to lose an hour.
2. **Confirm that the release is the cause** in two minutes. Did errors begin when the *first new pod* became ready, and do they come mostly from pods with the new image? If old pods fail too, look for shared causes: a migration, config, or a dependency.
3. **Save evidence quickly**: logs of failing pods, `kubectl get pods -o yaml`, the deployed digest, one failing request ID.
4. **Choose the fastest safe exit** from the table.
5. **Execute, then prove it from the user's side**, not from pod status.
6. **Make Git agree with production** before lifting the freeze.

## Decisions

| State | Action |
|---|---|
| Behaviour is behind a flag | Turn it off and stop there |
| Rollout partly done, old pods still serving | `kubectl rollout undo deployment/NAME` |
| Fully rolled out, no incompatible data change | Redeploy the previous digest |
| Migration already applied, additive | Roll back code, keep the schema |
| Old code cannot read the new data | Roll forward with the smallest fix, or disable the affected feature |
| Data is being corrupted | Stop writes first (maintenance mode, scale writers to zero), then decide |

Give roll-forward a time limit. If the fix is not deployed within 15 minutes, use the other route.

## Tool-specific recovery

- **Kubernetes.** `ProgressDeadlineExceeded` is only a report, after 600 seconds by default. The controller neither stops nor reverts. Undo a paused rollout only after `kubectl rollout resume`, as undo is refused while paused.
- **Helm.** For a release stuck in `pending-upgrade`, run `helm history RELEASE`, then `helm rollback RELEASE REVISION --wait`. Hooks that already ran, such as migrations, stay applied.
- **Argo CD.** Revert the commit. With self-heal on, `kubectl rollout undo` is reversed within seconds. If you must act on the cluster directly, disable automated sync first; for generated applications do that in the ApplicationSet, since an edit to the Application is overwritten.
- **StatefulSet.** After reverting, also delete the pod that is stuck on the bad revision, or the rollout never proceeds.

## Pitfalls

- **`rollout undo` restores only the pod template.** ConfigMaps and Secrets with the same name keep their new content, so old code runs with new config. This is the usual reason why undo "did nothing".
- **Undo twice returns to the bad version**, because each undo creates a new revision. Use `--to-revision=N` after reading `kubectl rollout history`.
- **Restarting everything together** adds a cold-cache and connection storm to the incident. Restart in portions.
- **Retries keep the outage going.** After the fix, queued client retries can hold the service at saturation. Shed load or raise capacity for a while.
- **A migration that stopped halfway** leaves a lock or a "dirty" marker in the migration table. Look at the actual schema before clearing the marker, and never re-run blindly. In MySQL, DDL is committed statement by statement.

## Verify

- Error rate and latency are back to the level before the release for 15 minutes, measured at the load balancer.
- Every serving pod runs the expected digest: `kubectl get pods -l app=NAME -o jsonpath='{range .items[*]}{.status.containerStatuses[*].imageID}{"\n"}{end}' | sort | uniq -c`.
- One critical user journey passes end to end, including reading data written during the bad release.
- Queues and dead-letter topics are draining, and records affected in the window are listed for repair.
- A dry run of the pipeline from the main branch does not redeploy the broken version.

## References

- [Deployment rollback and failed deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/#failed-deployment)
- [helm rollback](https://helm.sh/docs/helm/helm_rollback/)
- [Argo CD automated sync](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/)
