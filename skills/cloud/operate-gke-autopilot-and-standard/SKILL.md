---
name: operate-gke-autopilot-and-standard
description: Choose between GKE Autopilot and Standard and run either with controlled upgrades, IP planning and workload identity. Use when creating a GKE cluster, when nodes upgraded at a bad time, when Autopilot rejects or resizes pods, when pods cannot get IPs, or when pods get 403 from Google APIs. Not for generic pod debugging; see debug-kubernetes-pod-failures.
license: MIT
metadata:
  subcategory: gcp
  technologies: gcp, gke, kubernetes
  stage: operate
  level: senior
  environment: gke
  tools: gcloud, kubectl
  outputs: cluster mode decision, maintenance policy, ip plan, workload identity bindings
  related: debug-kubernetes-pod-failures, autoscale-kubernetes-workloads-and-nodes, set-kubernetes-requests-and-limits, run-services-on-cloud-run
  version: '1.0'
  provenance: original
---

# Operate GKE Autopilot and Standard

End state: the mode fits the workloads, upgrades land inside your window with a tested surge setting, and pods reach Google APIs with their own identity.

## Decisions

| Condition | Mode |
|---|---|
| Stateless services, small platform team, spend should follow pod requests | Autopilot |
| Privileged agents, host namespaces, custom kernels or unapproved CNI | Standard |
| Mostly simple, with a few awkward node pools | Standard cluster, with Autopilot-mode ComputeClasses for the ordinary workloads |

Before choosing Autopilot, list every DaemonSet and security agent. Autopilot blocks privileged containers and writable `hostPath` unless the vendor is on Google's allowlist, and `NET_ADMIN` needs a flag at cluster creation. One unsupported agent can decide the question.

## Workflow

1. **Plan pod IPs before creation.** Each node reserves a `/24` at the default 110 pods per node, so a `/17` pod range stops at 128 nodes however few pods run. In Standard, lower the maximum pods per node for large-pod pools; it cannot be changed later on an existing pool.
2. **Enrol in a release channel.** Running with no channel is deprecated. Use Regular for most clusters, Rapid only for early testing (it is outside the SLA), and Extended to hold a minor version for up to 24 months.
3. **Set a maintenance window and exclusions.** A "no upgrades" exclusion lasts at most 90 days, and 48 hours of availability must remain in every 92-day window. For longer, use "no minor or node upgrades", which can run to the end of support.
4. **Tune node upgrades.** The default is `maxSurge=1, maxUnavailable=0`, one node at a time. Large pools take days at that rate; raise surge if quota allows.
5. **Bind identity to the Kubernetes service account.** Autopilot always has Workload Identity Federation. In Standard, enabling it on the cluster leaves existing node pools unchanged, so update each with `--workload-metadata=GKE_METADATA`.
6. **Give every container explicit requests.** On Autopilot, requests decide billing and node choice, and missing ones are filled in with defaults.

## Pitfalls

- **A PodDisruptionBudget delays a drain by one hour at most.** After that, GKE evicts the pods anyway. A budget that never allows a disruption makes upgrades slow and still loses the pod.
- **Switching a node pool to GKE metadata is immediate for its pods.** Workloads that depended on the node's service account start receiving 403. Grant their own access first, or use a new pool.
- **Autopilot changes pod specs on admission.** Compare the live object with the manifest. On clusters without bursting support, CPU is rounded up to 0.25 vCPU steps and limits follow requests, which GitOps tools report as permanent drift.
- **Bursting appears only after a control plane restart** on clusters upgraded to a supporting version (1.30.2 or later).
- **Spot pods get 15 seconds**, whatever `terminationGracePeriodSeconds` says.
- **Batch pods are evicted by scale-down and upgrades.** On Autopilot, the annotation `cluster-autoscaler.kubernetes.io/safe-to-evict: "false"` protects them for up to 7 days. In Standard it blocks scale-down indefinitely.

## Verify

- From a pod, `curl -H 'Metadata-Flavor: Google' http://metadata.google.internal/computeMetadata/v1/instance/service-accounts/default/email` returns the workload identity, not the Compute default account.
- `gcloud container clusters describe "$CLUSTER" --location "$LOCATION" --format='yaml(releaseChannel,maintenancePolicy)'` matches the plan.
- Upgrade a staging pool under load and count failed requests.
- Alert on pod range utilisation above 80%.

## References

- [Maintenance windows and exclusions](https://docs.cloud.google.com/kubernetes-engine/docs/concepts/maintenance-windows-and-exclusions)
- [Autopilot resource requests](https://docs.cloud.google.com/kubernetes-engine/docs/concepts/autopilot-resource-requests)
- [Workload Identity Federation for GKE](https://docs.cloud.google.com/kubernetes-engine/docs/how-to/workload-identity)
- [Node pool upgrade strategies](https://docs.cloud.google.com/kubernetes-engine/docs/concepts/node-pool-upgrade-strategies)
