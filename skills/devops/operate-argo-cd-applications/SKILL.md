---
name: operate-argo-cd-applications
description: Run Argo CD so applications stay in sync without fighting other controllers, delete safely and upgrade cleanly. Use when an app flips between Synced and OutOfSync, sync hangs on a hook or wave, pruning removed something important, self-heal undoes a hotfix, or Argo CD 3.x upgrades fail with "metadata.annotations Too long".
license: MIT
metadata:
  subcategory: gitops
  technologies: argo-cd, kubernetes
  stage: operate
  level: senior
  environment: kubernetes
  tools: argocd, kubectl
  outputs: application and project configuration, sync policy, upgrade checklist
  related: author-helm-charts, layer-kustomize-overlays, recover-from-failed-deployment, detect-and-reconcile-infrastructure-drift, provide-ephemeral-preview-environments
  version: '1.0'
  provenance: original
---

# Operate Argo CD applications

End state: `OutOfSync` always means a real difference, deletions of important objects need a person, and anyone can say what a Git revert will do.

## Discover

```bash
argocd version --short
argocd app diff "$APP"
kubectl get applications -A -o custom-columns=NAME:.metadata.name,SYNC:.status.sync.status,HEALTH:.status.health.status,PROJECT:.spec.project
kubectl get deploy "$NAME" -o yaml --show-managed-fields | grep 'manager:' | sort | uniq -c
```

The managed-fields output names whoever else writes to the object, which is normally the cause of a permanent diff.

## Workflow

1. **Resolve diffs at the source.** Remove `replicas` when an HPA owns it. Only then use `ignoreDifferences`, scoped to one kind and one field or to a `managedFieldsManagers` entry.
2. **Add `RespectIgnoreDifferences=true`** if the ignored field must not be written either. Without it, the field is ignored for *status* but still overwritten at each sync.
3. **Enable automation in stages**: automated sync, then `selfHeal`, then `prune`. Before `prune`, protect what must not disappear:

   ```yaml
   metadata:
     annotations:
       argocd.argoproj.io/sync-options: Prune=confirm,Delete=confirm
   ```

   Put this on namespaces, CRDs, and persistent volume claims.
4. **Order with waves inside phases**, not with sleeps. A wave starts when the previous one is *Healthy*, so a custom resource without a health check gives no real ordering. Add a Lua check for it.
5. **Restrict projects.** The `default` AppProject permits any repository, cluster and kind. Give each team a project that lists its sources, destinations and cluster-scoped kinds.
6. **Generate applications with ApplicationSet**, and decide what happens when the generator returns less than before: `applicationsSync: create-update` prevents deletion.

## Decisions

| Situation | Action |
|---|---|
| Emergency change in the cluster with `selfHeal` on | Commit it. A manual edit is reverted in seconds |
| Rollback with automated sync on | Revert the commit. `argocd app rollback` is refused, except on 3.7 with rollback-aware sync enabled on every component and an updated CRD |
| Large CRDs or `Too long: may not be more than 262144 bytes` | `ServerSideApply=true` on that application |
| Webhook adds defaults you do not want in Git | Server-side diff, which leaves out mutating-webhook changes unless `IncludeMutationWebhook=true` |

## Pitfalls

- **Upgrading to 3.0 changes tracking** from label to annotation. Sync every application once afterwards, including those with `ApplyOutOfSyncOnly=true`, or resources deleted in the first sync are orphaned.
- **3.3 and later need server-side apply for Argo CD's own manifests.** `kubectl apply -n argocd --server-side --force-conflicts -f install.yaml`; the ApplicationSet CRD exceeds the annotation limit otherwise.
- **3.5 renders with Helm 4 and 3.6 uses server-side diff for `ServerSideApply` applications.** Expect some apps to become `OutOfSync` with no commit, and more API server load. Compare renders before upgrading.
- **Hook Jobs with `ttlSecondsAfterFinished`** may be deleted before Argo CD reads their result, and the sync hangs. Use `hook-delete-policy` instead.
- **Selective sync skips hooks**, so syncing just the Deployment also skips the migration.
- **Deleting an Application** deletes its resources only if it has the `resources-finalizer.argocd.argoproj.io` finalizer. Know which case applies before you type the command.
- **`argocd app sync --force`** deletes and recreates objects that cannot be patched, volumes and load balancer addresses included.

## Verify

- Run a hard refresh and wait 10 minutes with no commits. All applications remain `Synced`.
- Remove a protected object from Git in staging. The sync waits for confirmation.
- Edit a live object by hand and confirm the behaviour matches the policy you documented.
- Compare a rendered diff between the current and next Argo CD version for your most complex charts before each minor upgrade.

## References

- [Sync options](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/)
- [Sync phases and waves](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/)
- [Diff strategies](https://argo-cd.readthedocs.io/en/stable/user-guide/diff-strategies/)
- [Upgrading overview](https://argo-cd.readthedocs.io/en/stable/operator-manual/upgrading/overview/)
