---
name: manage-kubernetes-rbac-and-pod-security
description: Grant least-privilege access in Kubernetes and enforce Pod Security Standards without breaking workloads. Use when auditing who can read secrets or create pods, a service account gets "forbidden", replacing cluster-admin bindings, or pods are rejected with "violates PodSecurity restricted". Not for container runtime profiles; see harden-container-runtime.
license: MIT
metadata:
  subcategory: kubernetes
  technologies: kubernetes
  stage: maintain
  level: senior
  environment: kubernetes
  tools: kubectl
  outputs: roles and bindings, namespace security labels, access review
  related: harden-container-runtime, prevent-privilege-escalation-paths, federate-workload-identity-without-static-keys, design-zero-trust-service-access, manage-cloud-secrets-and-rotation
  version: '1.0'
  provenance: original
---

# Manage Kubernetes RBAC and pod security

End state: each subject can do what its job needs and nothing that leads to node or cluster control, and namespaces reject pods that could escape.

## Discover

```bash
kubectl get clusterrolebindings -o json | jq -r '.items[]
  | select(.roleRef.name=="cluster-admin") | [.metadata.name, (.subjects[]? | .kind + "/" + .name)] | @tsv'
kubectl auth can-i --list --as="system:serviceaccount:$NS:$SA" -n "$NS"
kubectl get ns -L pod-security.kubernetes.io/enforce
```

Credentials in the `system:masters` group bypass RBAC entirely and cannot be revoked without rotating the CA. Find any kubeconfig containing such a client certificate.

## Workflow

1. **Derive permissions from what is used.** Turn on audit logging at `Metadata` level for the subject, run its full cycle, including the rare monthly job, and grant the verbs observed.
2. **Prefer a RoleBinding to a ClusterRole.** This grants a shared set of rules in one namespace only.
3. **Bind groups from the identity provider, not people.** Keep one audited break-glass path for cluster-admin.
4. **Give every workload its own ServiceAccount**, and set `automountServiceAccountToken: false` where the API is not called.
5. **Roll out Pod Security in three steps** per namespace. Preview first, since the server prints existing violations:

   ```bash
   kubectl label --dry-run=server --overwrite ns "$NS" pod-security.kubernetes.io/enforce=restricted
   kubectl label --overwrite ns "$NS" \
     pod-security.kubernetes.io/warn=restricted pod-security.kubernetes.io/audit=restricted
   kubectl label --overwrite ns "$NS" \
     pod-security.kubernetes.io/enforce=restricted pod-security.kubernetes.io/enforce-version=v1.38
   ```

   Pin `enforce-version` to your cluster's minor version, or an upgrade may tighten the policy unannounced.
6. **Put privileged agents** (CNI, storage, monitoring) in dedicated namespaces rather than exempting whole teams.

## Decisions: permissions that equal more than they say

| Grant | Effective power |
|---|---|
| `create pods` in a namespace | Use of every Secret and ServiceAccount in it |
| `list` or `watch` on secrets | Full contents, even without `get` |
| `escalate`, `bind` or `impersonate` | Any permission the target has |
| `nodes/proxy` | Command execution in pods on that node through the kubelet API |
| `create` on `serviceaccounts/token` | Acting as those accounts |
| Update on admission webhook configurations | Seeing and altering every matching object |

## Pitfalls

- **RBAC has no deny rule.** Removing one binding changes nothing if another still grants access, so check with `can-i`, not by reading YAML.
- **`resourceNames` does not limit `list` or `create`** in the way people expect. `create` cannot be restricted by name, because the name is not known at authorisation time.
- **Pod Security blocks pods, not Deployments.** A violating Deployment is accepted with a warning, and the rejection is an event on its ReplicaSet. In CI the rollout just times out.
- **`roleRef` is immutable.** Changing it means deleting and recreating the binding, with a gap in access. Create the new binding first.
- **`restricted` needs four explicit fields** that charts often lack: `runAsNonRoot: true`, `allowPrivilegeEscalation: false`, `capabilities.drop: ["ALL"]` and a `seccompProfile`.
- **Aggregated roles grow by themselves.** Installing an operator can add rules to `edit` and `view` through aggregation labels.

## Verify

- For each subject, assert both sides: `kubectl auth can-i VERB RESOURCE --as=...` returns `yes` for its needs, and `no` for `create pods --subresource=exec`, `get secrets` and `'*' '*'`.
- Apply a pod with `privileged: true` in an enforced namespace. It is refused.
- Watch the API audit log for `403` responses during a full business cycle after tightening.
- Where user namespaces are available (`hostUsers: false`, stable in 1.36), confirm that `/proc/self/uid_map` in the pod shows a non-zero host range.

## References

- [RBAC good practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/)
- [Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/)
- [Enforce standards with namespace labels](https://kubernetes.io/docs/tasks/configure-pod-container/enforce-standards-namespace-labels/)
