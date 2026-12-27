---
name: prevent-cascading-failures
description: Find and remove the feedback loops that turn one failing component into a total outage, and recover a system that stays down after its trigger is gone. Use when instances crash one after another, a restarted service dies immediately, removing the cause does not restore health, or when reviewing an architecture for overload risk. Not for individual mechanisms; see implement-load-shedding or implement-circuit-breakers.
license: MIT
metadata:
  subcategory: resilience
  technologies: kubernetes, envoy, any
  stage: design
  level: staff
  environment: distributed systems
  tools: load testing tool, load balancer controls
  outputs: feedback loop inventory, recovery procedure, overload test
  related: implement-load-shedding, implement-retries-with-backoff-and-jitter, prevent-cache-stampedes, configure-kubernetes-probes-and-shutdown, propagate-timeouts-and-deadlines
  version: '1.0'
  provenance: original
---

# Prevent cascading failures

End state: loss of one unit costs its share of capacity and no more, and there is a rehearsed procedure to bring the system up from zero under full demand.

## If it is happening now

1. **Cut load drastically at the edge**, to a level at which the system is obviously stable. Partial cuts often fail, because the feedback loop sustains itself at loads the healthy system used to carry. Google's SRE book suggests going as low as 1%.
2. **Stop the amplifiers**: disable client and mesh retries, pause batch jobs and queue consumers, turn off optional features.
3. **Stop the executioner.** Relax liveness probes that kill slow but working instances, and freeze the autoscaler if it is churning.
4. **Bring capacity up without traffic, warm caches, then ramp** in steps (1, 10, 25, 50, 100%), holding each until latency and hit rate settle.
5. **Only then remove the trigger**, if that is not already done. Fixing it alone may not help.

## Workflow

1. **Inventory the loops.** For every tier ask "when this slows, does something send it *more* work?"

   | Loop | Signature | Break it with |
   |---|---|---|
   | Retries | Request rate rises while success falls | Retry budget, one retrying layer |
   | Redistribution | Instances fail in sequence, each faster than the last | Headroom for a lost zone, shedding |
   | Cold cache | Restarted tier hits the database at many times the usual rate | Warm-up, request coalescing |
   | Health-check kills | Restarts correlate with load, not with bugs | Liveness free of dependencies, longer thresholds |
   | Memory and GC | Queues grow, collection time rises, throughput falls | Bounded queues |
   | Connection storms | Thousands of clients reconnect and handshake at once | Jittered reconnect, connection rate limit |
   | Failover | The standby takes full load and dies likewise | Test the standby at peak |

2. **Hold capacity for N-1.** Load per survivor after losing one of three zones increases by half.
3. **Keep readiness probes local.** If every replica checks the shared database in its readiness endpoint, one database blip removes all of them at once and the balancer has nowhere to send traffic.
4. **Know the balancer's panic behaviour.** Envoy ignores health when fewer than 50% of hosts are healthy and spreads traffic to all. This prevents pile-on, but surprises people who expect unhealthy hosts to receive none.
5. **Find the vulnerable zone.** A system may run stably at 80% load yet be unable to *return* from a short overload at 80%. Test recovery at operating load, not merely peak throughput.

## Pitfalls

- **Adding capacity to the wrong tier.** More web servers open more connections to the drowning database.
- **Circular dependencies at start.** Service A needs B to boot and B needs A; nobody learns this until both are down. Include DNS, secrets, SSO and the deployment system in the map.
- **Rate limits per instance** weaken as the autoscaler adds instances.
- **Lengthening timeouts under pressure** holds more requests in flight, which consumes the memory that is running out.

## Verify

- Under production-like peak load kill a third of the instances at once. Error rate spikes briefly and settles without intervention.
- Apply 2x load for five minutes and return to normal. Latency is back within the objective in a few minutes; if it is not, a loop remains.
- Cold-start the entire stack in staging with full traffic waiting, following the written procedure, and record the duration.

## References

- [Google SRE Book: Addressing cascading failures](https://sre.google/sre-book/addressing-cascading-failures/)
- [Metastable failures in the wild (OSDI 2022)](https://www.usenix.org/conference/osdi22/presentation/huang-lexiang)
- [Envoy panic threshold](https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/upstream/load_balancing/panic_threshold)
