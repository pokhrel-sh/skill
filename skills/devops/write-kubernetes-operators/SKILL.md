---
name: write-kubernetes-operators
description: Build a Kubernetes operator with kubebuilder and controller-runtime that reconciles idempotently, reports status and cleans up. Use when designing a CRD, a controller loops endlessly or hits "the object has been modified", resources hang on a finalizer, or deciding between an operator, a Helm chart and a job. Not for running an existing database operator; see run-stateful-workloads-on-kubernetes.
license: MIT
metadata:
  subcategory: kubernetes
  technologies: kubernetes, go, controller-runtime
  stage: implement
  level: senior
  environment: kubernetes
  tools: kubebuilder, kubectl, go
  outputs: CRD, controller, envtest suite, RBAC manifests
  related: run-stateful-workloads-on-kubernetes, manage-kubernetes-rbac-and-pod-security, design-stable-library-apis, design-idempotent-distributed-operations, model-state-machines-explicitly
  version: '1.0'
  provenance: original
---

# Write Kubernetes operators

End state: applying the same resource any number of times converges to the same result, the status explains what is happening, and deletion leaves nothing behind.

## Decisions

- *Is a controller needed?* Only if something must be continuously corrected or sequenced after install. If the job ends when manifests are applied, a Helm chart is cheaper to own.
- *Spec shape*: describe the desired outcome, not steps. A field like `restartNow: true` is a command and has no stable meaning when reconciled twice.
- *One kind per controller.* Let controllers cooperate through the API rather than calling each other.

## Workflow

1. **Design the API**: `spec` for intent, `status` as a subresource with `conditions` and `observedGeneration`. Validate in the CRD with CEL (`x-kubernetes-validations`) before considering a webhook, which can block the API when it is down.
2. **Write reconcile as a function of current state.** Never branch on which event arrived; events are merged, dropped and replayed after restart.
3. **Follow a fixed order**: fetch, return if not found, handle deletion, ensure finalizer, compute desired children, apply, update status, decide on requeue.
4. **Apply children with server-side apply** under your own field owner, and set only fields you care about:

   ```go
   dep := appsv1ac.Deployment(obj.Name, obj.Namespace).
       WithOwnerReferences(owner).
       WithSpec(desiredSpec(obj))
   err := r.Apply(ctx, dep, client.FieldOwner("widget-controller"), client.ForceOwnership)
   ```

5. **Use a finalizer only for resources outside the cluster.** Children with an owner reference are garbage collected. Make external deletion succeed when the object is already gone.
6. **Return errors for unexpected failures** (exponential back-off) and `RequeueAfter` for expected waiting. A terminal user mistake should set a condition and wait for a new spec, wrapped in `reconcile.TerminalError`.
7. **Scope the cache.** Reading one Secret through the default client starts a watch that caches every Secret the controller may see. Restrict it by namespace or label in the manager's cache options.

## Pitfalls

- **Endless reconcile loop.** Writing a timestamp or an unchanged status each time triggers your own watch. Update status only when it differs, and filter with `GenerationChangedPredicate`, remembering that this also hides label and annotation changes.
- **Reads after writes can be stale.** The cache lags, so "create if not found" can run twice. Use deterministic names and treat `AlreadyExists` as success; `generateName` creates duplicates.
- **`the object has been modified; please apply your changes to the latest version`** is an ordinary conflict. Requeue or patch; do not retry with the old object in a loop.
- **Owner references do not cross namespaces.** A namespaced owner for a cluster-scoped or other-namespace child is treated as missing, and the child may be collected.
- **Removing the operator before its resources** leaves finalizers that nobody handles, and the namespace stays `Terminating`. Uninstall in order: custom resources, controller, CRDs. Deleting a CRD deletes all its objects.
- **Upgrading to controller-runtime 0.23** moves recorded events to the `events.k8s.io` API group. Without the matching RBAC rule events disappear quietly.
- **Changing the storage version** leaves old objects stored in the old version until they are rewritten. Do not drop it from the CRD while it is in `status.storedVersions`.

## Verify

- With `envtest`, reconcile twice and compare child `resourceVersion` values. They do not change on the second pass.
- Garbage collection does not run in `envtest`, since no controller manager exists there. Test deletion on a real cluster such as kind.
- Kill the controller between each side effect. After restart, it converges without duplicates.
- Delete a child by hand and see it return. Edit a field you do not own and see it left alone.
- At rest, `controller_runtime_reconcile_total` rises only with the resync period.

## References

- [Kubebuilder book](https://book.kubebuilder.io/)
- [Kubernetes API conventions](https://github.com/kubernetes/community/blob/master/contributors/devel/sig-architecture/api-conventions.md)
- [Finalizers](https://kubernetes.io/docs/concepts/overview/working-with-objects/finalizers/)
- [controller-runtime releases](https://github.com/kubernetes-sigs/controller-runtime/releases)
