---
name: debug-kubernetes-pod-failures
description: Work from pod status to root cause for Pending, ImagePullBackOff, CrashLoopBackOff, CreateContainerConfigError, stuck Terminating and never-Ready pods. Use when a rollout is stuck, kubectl shows 0/1 or many restarts, or a scheduler event says "0/12 nodes are available". Not for services that run but cannot be reached; see debug-kubernetes-networking.
license: MIT
metadata:
  subcategory: kubernetes
  technologies: kubernetes
  stage: debug
  level: junior
  environment: kubernetes
  tools: kubectl
  outputs: root cause, corrected manifest, note of evidence
  related: debug-kubernetes-networking, diagnose-kubernetes-memory-pressure, configure-kubernetes-probes-and-shutdown, debug-crashing-containers, recover-from-failed-deployment
  version: '1.0'
  provenance: original
---

# Debug Kubernetes pod failures

End state: one sentence explains the failure, backed by an event, exit code or log line, and the replacement pod becomes Ready without manual help.

## Workflow

1. **Capture evidence before deleting the pod.**

   ```bash
   kubectl get pod "$POD" -o wide
   kubectl events --for "pod/$POD"
   kubectl describe pod "$POD"
   kubectl logs "$POD" --all-containers --previous --tail=200
   ```

   `--previous` is the important flag in a crash loop: without it you read the new attempt, which has not failed yet.
2. **If production is broken, roll back first** and debug the saved evidence or a copy.
3. **Follow the status** in the table.
4. **Look one level up when no pod exists.** Quota, admission webhooks and Pod Security rejections are recorded on the ReplicaSet: `kubectl describe rs -l app=NAME`.
5. **Get inside without changing the original.** Attach tools with `kubectl debug -it "$POD" --image=busybox --target=CONTAINER --profile=general`. For a container that dies at once, copy it with a different command: `kubectl debug "$POD" -it --copy-to=dbg --container=CONTAINER -- sh`.
6. **Fix the manifest or image, not the pod.** Edits to a pod disappear at the next rollout.

## Decisions

| Status | Usual cause | Decisive check |
|---|---|---|
| `Pending`, no node assigned | Requests, taints, affinity, or volume zone | Scheduler event; its counts add up to the node total, so read every clause |
| `Pending`, node assigned, `ContainerCreating` | Volume attach, CNI, missing ConfigMap | `FailedMount` or `FailedCreatePodSandBox` events |
| `ImagePullBackOff` | Wrong tag, missing pull secret, rate limit, wrong architecture | Full message in `describe`: `not found`, `unauthorized`, `toomanyrequests`, `no match for platform` |
| `CreateContainerConfigError` | Missing Secret or ConfigMap *key* | The message names it |
| `Init:CrashLoopBackOff` | Init container | `kubectl logs "$POD" -c INIT_NAME` |
| `CrashLoopBackOff`, exit 0 | Process completed; a Deployment always restarts it | Use a Job, or keep the process in the foreground |
| Running, `0/1` | Readiness failing | `Unhealthy` events show the probe's response |
| `Terminating` for a long time | Finalizer, or node gone | `.metadata.finalizers` and node status |

## Pitfalls

- **CrashLoopBackOff is a wait, not an error.** The delay doubles from 10 s to 5 minutes, so a fixed dependency can look broken for five more minutes. Delete the pod to retry at once.
- **Restarts by the liveness probe look like crashes.** Exit 137 or 143 plus a `Killing` event saying `failed liveness probe` means the application may be merely slow.
- **`runAsNonRoot` with a named user fails.** The kubelet cannot prove that `USER app` is not root and reports `image has non-numeric user`. Use a numeric `USER 10001` or set `runAsUser`.
- **ConfigMap edits do not restart pods.** Environment variables stay old until a rollout; mounted files update after a delay, but `subPath` mounts never do.
- **`kubectl delete pod --force` on a StatefulSet** removes only the API object. If the node still runs the container, two copies may write to one volume.
- **`:latest` hides the difference between nodes.** One node cached an older image, so identical pods behave differently; compare `.status.containerStatuses[].imageID`.

## Verify

- `kubectl rollout status deployment/NAME --timeout=5m` succeeds, with `restartCount` stable for at least 10 minutes, the time after which the back-off resets.
- Delete one healthy pod. Its replacement becomes Ready unaided.
- Remove debugging copies: `kubectl delete pod dbg`.

## References

- [Debug running pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/)
- [Pod lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/)
- [Determine the reason for pod failure](https://kubernetes.io/docs/tasks/debug/debug-application/determine-reason-pod-failure/)
