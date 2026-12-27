---
name: configure-kubernetes-probes-and-shutdown
description: Set startup, readiness and liveness probes plus preStop and grace periods so rollouts drop no requests and slow starts are not killed. Use when deploys cause 502 or connection refused errors, liveness probes restart pods under load, a sidecar exits before the app, or pods take the full 30 seconds to stop. Application-side signal handling is in coordinate-graceful-shutdown.
license: MIT
metadata:
  subcategory: kubernetes
  technologies: kubernetes
  stage: implement
  level: mid
  environment: kubernetes
  tools: kubectl, load generator
  outputs: probe and lifecycle configuration, rollout test under load
  related: coordinate-graceful-shutdown, debug-kubernetes-pod-failures, implement-blue-green-deployments, design-graceful-degradation, handle-unix-signals-correctly
  version: '1.0'
  provenance: original
---

# Configure Kubernetes probes and shutdown

End state: a rolling update and a node drain under load produce no failed requests, and a pod is restarted only when a restart would help it.

## Workflow

1. **Give each probe one question.**
   - *Startup*: has initialisation finished? Allow `failureThreshold × periodSeconds` to cover the slowest start you have measured.
   - *Readiness*: should this replica get new traffic now?
   - *Liveness*: is the process stuck in a way only a restart fixes? If you cannot name such a state, leave it out.
2. **Keep shared dependencies out of both.** If liveness checks the database, a database outage restarts the entire fleet. If readiness does, every endpoint disappears together and clients get connection errors instead of a meaningful 503.
3. **Raise `timeoutSeconds`.** The default is 1 second, which a garbage collection pause or a throttled CPU exceeds.
4. **Delay shutdown for endpoint propagation.** SIGTERM and endpoint removal happen in parallel, so new connections still arrive for some seconds:

   ```yaml
   spec:
     terminationGracePeriodSeconds: 45
     containers:
       - name: api
         startupProbe:
           httpGet: { path: /livez, port: 8080 }
           periodSeconds: 5
           failureThreshold: 30
         readinessProbe:
           httpGet: { path: /readyz, port: 8080 }
           periodSeconds: 5
           timeoutSeconds: 3
         livenessProbe:
           httpGet: { path: /livez, port: 8080 }
           periodSeconds: 10
           timeoutSeconds: 5
           failureThreshold: 6
         lifecycle:
           preStop:
             sleep: { seconds: 10 }
   ```

   The native `sleep` action needs no shell in the image. It is on by default from Kubernetes 1.30 and stable in 1.34.
5. **Budget the grace period**: `preStop` + longest request + cleanup. The clock starts before `preStop`, not after it.
6. **Make helper containers native sidecars**, meaning `initContainers` with `restartPolicy: Always` (on by default from 1.29, stable in 1.33). They start before the application and stop after it.
7. **Protect against drains** with a PodDisruptionBudget, and set `minReadySeconds` so that a pod that fails after 20 seconds stops the rollout.

## Decisions

| Situation | Setting |
|---|---|
| Load balancer targets pod IPs directly | `preStop` at least as long as its deregistration delay, plus a readiness gate if the controller offers one |
| Long-lived WebSocket or gRPC streams | Server sends a close or GOAWAY during drain, and the grace period covers it |
| Hung process, long pod-level grace | Set `terminationGracePeriodSeconds` on the liveness probe itself, so recovery is not delayed |
| Queue consumer without HTTP | No readiness probe; an exec or file-age check for liveness |

## Pitfalls

- **`initialDelaySeconds` is a guess that costs every start.** A startup probe ends as soon as the application is ready and suspends the other two until then.
- **Redirects count as success.** Any status from 200 to 399 passes, and a redirect to another host is not followed, so `/health` answering 302 to a login page is "healthy".
- **Exec probes fork inside the container.** On dense nodes with short periods their CPU and PID cost is noticeable; prefer HTTP or gRPC.
- **The process never sees SIGTERM** if a shell is PID 1. The symptom is that every pod takes exactly the grace period to stop.
- **PDBs do not apply to rolling updates or crashes**, only to evictions. `maxUnavailable` on the Deployment governs updates.

## Verify

- Run steady load through the real entry point and execute `kubectl rollout restart deployment/api`. Zero non-2xx responses and zero connection resets.
- Repeat with `kubectl drain` on a node that hosts a replica.
- Block the database in staging. Restart counts stay flat.
- Measure stop time: from the `Killing` event to deletion it is shorter than the grace period.

## References

- [Pod probes](https://kubernetes.io/docs/concepts/workloads/pods/probes/)
- [Pod termination](https://kubernetes.io/docs/concepts/workloads/pods/pod-termination/)
- [Sidecar containers](https://kubernetes.io/docs/concepts/workloads/pods/sidecar-containers/)
