---
name: autoscale-kubernetes-workloads-and-nodes
description: Configure HPA, KEDA, VPA and node autoscalers such as Karpenter so capacity follows load without flapping or evicting critical pods. Use when an HPA shows unknown metrics, scaling reacts too late, replicas flap, nodes churn or never scale down, or a queue consumer should scale to zero. Not for choosing the request values themselves; see set-kubernetes-requests-and-limits.
license: MIT
metadata:
  subcategory: kubernetes
  technologies: kubernetes, keda, karpenter
  stage: operate
  level: senior
  environment: kubernetes
  tools: kubectl, promql
  outputs: HPA and node pool configuration, load-test evidence
  related: set-kubernetes-requests-and-limits, autoscale-compute-with-correct-signals, plan-commitment-and-spot-purchases, forecast-service-capacity, design-realistic-load-tests
  version: '1.0'
  provenance: original
---

# Autoscale Kubernetes workloads and nodes

End state: at the design spike, new pods are serving before latency breaks its target, and scale-in never interrupts work.

## Discover

Measure the whole delay from load to usable capacity: metric scrape and window, HPA sync (15 s), pod scheduling, node provisioning, image pull, application start. If the total exceeds how fast your traffic can double, no tuning of the HPA will fix it. You need headroom.

## Workflow

1. **Choose a signal that leads.** In-flight requests or queue depth per pod rise before CPU does. For CPU, target the level where latency was still acceptable in a load test; 60 to 70% of request is a starting point.
2. **Remove `replicas` from the manifest** once an HPA owns it, or every GitOps sync resets the count.
3. **Shape the behaviour**: react immediately upward, slowly downward.

   ```yaml
   apiVersion: autoscaling/v2
   kind: HorizontalPodAutoscaler
   metadata: { name: api }
   spec:
     scaleTargetRef: { apiVersion: apps/v1, kind: Deployment, name: api }
     minReplicas: 4
     maxReplicas: 60
     metrics:
       - type: ContainerResource
         containerResource:
           name: cpu
           container: api
           target: { type: Utilization, averageUtilization: 65 }
     behavior:
       scaleDown:
         stabilizationWindowSeconds: 300
         policies: [{ type: Percent, value: 20, periodSeconds: 60 }]
   ```

   `ContainerResource` ignores sidecars, which otherwise dilute the average.
4. **Keep spare room** with a low-priority pause Deployment sized to one node's worth of pods. Real pods preempt it immediately while a replacement node starts.
5. **Bound node disruption.** In Karpenter v1 set `disruption.budgets` with reasons and schedules. The default allows 10% of a NodePool's nodes at a time.
6. **Protect long jobs** with `karpenter.sh/do-not-disrupt: "true"` on the pod, and set the NodePool's `terminationGracePeriod`, because such pods can otherwise block a drain for ever.

## Decisions

| Need | Use |
|---|---|
| Scale on queue lag or other external events | KEDA |
| Scale to zero | KEDA, or `minReplicas: 0` with an object or external metric (on by default from Kubernetes 1.37). CPU cannot wake a workload with no pods |
| Right-size a workload that cannot run more replicas | VPA with `InPlaceOrRecreate` |
| HPA on CPU and VPA together | Do not let both act on the same resource; VPA changes the denominator the HPA uses |
| Known daily peak | Scheduled `minReplicas`, for example with KEDA's cron scaler |

## Pitfalls

- **`<unknown>/65%`** usually means that some container in the pod has no CPU request. With `Resource` metrics one missing sidecar request disables the calculation.
- **A change under 10% does nothing.** That is the default tolerance. From Kubernetes 1.37 `behavior.scaleUp.tolerance` is a stable field; at 100 replicas the default hides a 9-pod shortfall.
- **Consolidation is aggressive by default.** Karpenter's `consolidateAfter` is `0s` with `WhenEmptyOrUnderutilized`. Raise it for spiky workloads, or choose the `Balanced` policy where your version has it.
- **Expiry and spot interruption ignore budgets and `do-not-disrupt`.** `expireAfter` defaults to 720h, so every node goes eventually.
- **A PDB with `maxUnavailable: 0`** or a single replica with `minAvailable: 1` blocks consolidation and upgrades. Karpenter reports it as an `Unconsolidatable` event.
- **More pods can make it worse.** If the bottleneck is a database, scale-out exhausts its connections. Cap `maxReplicas` at what the dependency survives.

## Verify

- Load-test with the real ramp. Plot demand, desired, ready replicas and p99 on one time axis; note the gap between desired and ready.
- Hold steady load for 30 minutes. The replica count does not oscillate.
- Trigger consolidation during load and count failed requests: zero.
- `kubectl describe hpa` shows `ScalingLimited: False` at the design peak.

## References

- [Horizontal pod autoscaling](https://kubernetes.io/docs/concepts/workloads/autoscaling/horizontal-pod-autoscale/)
- [Karpenter disruption](https://karpenter.sh/docs/concepts/disruption/)
- [KEDA ScaledObject specification](https://keda.sh/docs/latest/reference/scaledobject-spec/)
