---
name: run-chaos-experiments
description: Plan and run controlled fault injection with a hypothesis, limited blast radius and automatic abort, using tc netem, Toxiproxy, Chaos Mesh or AWS FIS. Use when asked to do chaos engineering, to prove a timeout or failover actually works, to prepare a game day, or after an incident to confirm the fix. Not for full site recovery drills; see exercise-disaster-recovery.
license: MIT
metadata:
  subcategory: resilience
  technologies: chaos mesh, toxiproxy, aws fis, linux
  stage: test
  level: senior
  environment: kubernetes, linux, aws
  tools: tc, toxiproxy, chaos mesh, aws fis
  outputs: experiment plan, abort automation, findings with fixes
  related: exercise-disaster-recovery, implement-circuit-breakers, prevent-cascading-failures, propagate-timeouts-and-deadlines, command-production-incidents
  version: '1.0'
  provenance: original
---

# Run chaos experiments

End state: a specific resilience claim confirmed or refuted by evidence, with the fault removed automatically even if the operator's laptop dies.

## Workflow

1. **Write the claim as a prediction with numbers.** "With Redis unreachable for 5 minutes, checkout success stays above 99.5% and p99 below 900 ms; the cache-degraded alert fires within 2 minutes." If the team already knows it will fail, fix that first; there is nothing to learn.
2. **Define steady state by a user-facing metric**, recorded on a control group simultaneously where possible.
3. **Set abort conditions and wire them.** In AWS FIS attach a CloudWatch alarm as a stop condition, since the service allows templates without one. Elsewhere, make the fault expire by itself.
4. **Start small**: staging, then one production instance, then 5% of traffic, then one zone. Run in working hours with owners present and no concurrent release.
5. **Inject the fault that matches reality.** Slowness and partial loss reveal far more than clean crashes.

   ```bash
   # expires after 5 minutes even if this shell is lost
   sudo systemd-run --on-active=300 tc qdisc del dev "$IFACE" root
   sudo tc qdisc add dev "$IFACE" root netem delay 300ms 50ms loss 1%
   ```

   ```yaml
   apiVersion: chaos-mesh.org/v1alpha1
   kind: NetworkChaos
   metadata: {name: redis-latency, namespace: chaos}
   spec:
     action: delay
     mode: fixed-percent
     value: "10"
     selector:
       namespaces: [shop]
       labelSelectors: {app: checkout}
     direction: to
     target:
       mode: all
       selector:
         namespaces: [shop]
         labelSelectors: {app: redis}
     delay: {latency: 300ms, jitter: 50ms}
     duration: 5m
   ```

6. **Observe detection as well as survival.** Did the right alert fire, and did the dashboard point to the fault? A system that survives silently will surprise you when a second fault arrives.
7. **Record result, fix, rerun.** Turn confirmed experiments into scheduled ones, because resilience erodes with each release.

## First experiments worth running

| Fault | Commonly finds |
|---|---|
| Dependency accepts connections and never answers | Missing timeout |
| DNS resolution fails | Startup dependence, no caching |
| Kill one pod mid-request | No graceful shutdown |
| Fill a volume to 100% | Logging blocks the application |
| Clock moved forward 10 minutes | Token and certificate validation |
| Expired credential | No reload without restart |

## Pitfalls

- **netem shapes egress only.** Delay on one host affects replies it sends, not packets it receives. It also hits SSH and health checks on the same interface, so filter by destination or keep the timer above.
- **Loss on loopback or same-node pods** never happens if traffic bypasses the interface you changed. Confirm with `ping` or a request before interpreting "no effect".
- **Pod kill as the entire programme.** Kubernetes already handles that. Gray failure is what hurts.
- **Experimenting with an empty error budget** makes real users pay twice. Check it first.
- **Shared tenants.** The cache you break may serve another team; look up consumers beforehand.

## Verify

- Prove the abort path before the experiment: trigger it with a no-op fault and confirm cleanup.
- Afterwards `tc qdisc show dev "$IFACE"` and `kubectl get networkchaos -A` show nothing left.
- The report states prediction, observation, the difference and a ticket for each gap.

## References

- [Principles of chaos engineering](https://principlesofchaos.org/)
- [Chaos Mesh: simulate network faults](https://chaos-mesh.org/docs/simulate-network-chaos-on-kubernetes/)
- [AWS FIS stop conditions](https://docs.aws.amazon.com/fis/latest/userguide/stop-conditions.html)
