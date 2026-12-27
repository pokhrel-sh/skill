---
name: decide-monolith-versus-microservices
description: Decide with evidence whether a system or a specific part of it should be one deployable or several, and record what would reverse the choice. Use when a team asks "should we go microservices", when a rewrite proposal cites scaling or team autonomy, when starting a product, or when releases queue behind each other. Not for finding where the cuts go; see identify-service-boundaries-with-bounded-contexts.
license: MIT
metadata:
  subcategory: styles
  technologies: any
  stage: design
  level: staff
  environment: any
  tools: git, deployment history
  outputs: scored decision, architecture decision record, reversal triggers
  related: identify-service-boundaries-with-bounded-contexts, structure-modular-monolith, merge-microservices-back, write-architecture-decision-records, extract-service-from-monolith
  version: '1.0'
  provenance: original
---

# Decide between a monolith and microservices

End state: a decision per component, tied to a measured constraint, with a number that would change your mind.

## Discover

Collect these before any opinion. Most take an hour from git and the deploy log.

| Measure | How | Points towards splitting when |
|---|---|---|
| Release contention | Median time from merge to production, and share of releases blocked or reverted by another team's change | Waiting dominates and the blockers come from unrelated areas |
| Resource shape | CPU, memory and GPU profile per area at peak | One area needs hardware or a scaling curve that would multiply the whole fleet's cost |
| Failure coupling | Incidents where an unimportant area took down an important one | Repeated, and a bulkhead or separate process pool did not fix it |
| Compliance scope | Which code touches card, health or key material | Isolation shrinks what is audited |
| Team count | Teams committing weekly to the same deployable | More than a handful of teams that cannot coordinate a release train |

## Workflow

1. **Name the constraint in one sentence with its number.** "Deploys wait 6 hours for the shared test suite" is a constraint. "We need to scale" is not: a stateless monolith scales horizontally, and the database is usually the actual limit, which a split does not lift by itself.
2. **Try the cheaper fix on paper first**: faster CI, feature flags, a second deployment of the same artifact serving only the heavy route, a separate worker pool, enforced modules. Running one build with different roles solves many resource-shape and blast-radius cases without a network boundary.
3. **Price the split.** Per new service count: pipeline, on-call, dashboards, dependency patching, local development, a versioned contract, and for each former transaction a saga or an accepted inconsistency.
4. **Compute the availability and latency cost** of the new call chain. Five services in series at 99.9% give 99.5%, about 3.6 hours of downtime in 30 days against 43 minutes for one.
5. **Decide per component.** The usual good answer is a monolith plus one or two services that earned it.
6. **Record reversal triggers** as measurable events, for example "a third team owns code here" or "peak CPU of image rendering passes 40% of the fleet".

## Decisions

- Domain still moving weekly: stay with one deployable. Moving a boundary in-process is a refactor; across services it is a migration with two owners.
- Fewer services than teams is healthy. More services than engineers who can debug them at night is the common failure.
- No automated deployment, central tracing or rollback today: build those first. They are prerequisites, and a split without them multiplies the pain that motivated it.
- Different language or runtime genuinely required, such as a GPU model server: split that piece and stop there.

## Pitfalls

- **A distributed monolith** passes every diagram review. The test is behavioural: if services must be released together, or share a database, you bought the network and kept the coupling.
- **Splitting by entity** (user service, product service) makes each feature a multi-service change, because features cut across entities.
- **Counting only compute.** Prime Video described moving a monitoring tool from orchestrated serverless components into one process mainly because state transitions and data transfer between components dominated cost.
- **Resume-driven and org-chart-driven arguments** surface as unfalsifiable words such as "agility". Ask which measure above should move and by when.

## Verify

- Take the last 20 merged features and replay them against the proposed split. If more than about a quarter would span services, the cut is wrong or premature.
- Someone who opposed the decision can state its trigger for reversal without looking it up.
- After the first extraction, compare the named constraint's number with its baseline before approving a second.

## References

- [Monolith First, Martin Fowler](https://martinfowler.com/bliki/MonolithFirst.html)
- [Prime Video on consolidating a monitoring service](https://www.primevideotech.com/video-streaming/scaling-up-the-prime-video-audio-video-monitoring-service-and-reducing-costs-by-90)
- [AWS Well-Architected: availability arithmetic](https://docs.aws.amazon.com/wellarchitected/latest/reliability-pillar/availability.html)
