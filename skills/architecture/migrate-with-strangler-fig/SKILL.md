---
name: migrate-with-strangler-fig
description: Replace an old system piece by piece behind a routing layer, choosing the order, running both in parallel and actually switching the old one off. Use when a rewrite is proposed for a system that must keep running, when an earlier big-bang rewrite failed, when a migration has been "80% done" for a year, or when old and new must share users and data for months. Not for lifting one module out of a healthy codebase; see extract-service-from-monolith.
license: MIT
metadata:
  subcategory: evolution
  technologies: any, nginx, envoy, cdc
  stage: migrate
  level: staff
  environment: production system
  tools: reverse proxy, change data capture
  outputs: capability map with order, routing layer, parallel-run report, decommission checklist
  related: extract-service-from-monolith, integrate-legacy-systems, design-anti-corruption-layer, characterize-legacy-code-before-change, remove-dead-code-safely
  version: '1.0'
  provenance: original
---

# Migrate with a strangler fig

End state: the old system is off, its database archived, its licences cancelled. Everything before that is partial, and costs more than either system alone.

## Workflow

1. **Put the router in first, with all routes pointing to the old system.** Ship it alone and let it run for a week or two. It proves session handling, headers, uploads and timeouts while there is nothing else to blame.
2. **Inventory by observed use**, not by code. Six to twelve months of access logs and job schedules, including the yearly tax export. Ask for each capability: move, replace with a product, or delete. Deleting is the cheapest migration.
3. **Order the slices.**
   - First: small, visible, read-mostly, with few data ties. Its purpose is to prove pipeline, routing, single sign-on and monitoring.
   - Second: the capability with the greatest business value or risk. Leaving the hardest to the end is how programmes stall at 80%.
   - Shared reference data moves with its main writer.
4. **Give every slice one writer for its data at any time.** The other side gets a read-only copy by change capture or events. If both must write for a while, limit that to days and reconcile hourly.
5. **Prove equivalence before the switch.** Mirror real reads to the new side, compare, and sort differences into bug in new, bug in old, and acceptable. Old bugs that users depend on need a decision, not a silent fix.
6. **Shift by cohort**: internal users, then 1%, 10%, 50%, 100%, keyed by user or tenant so nobody alternates between two versions.
7. **Decommission each slice before starting the third one after it.** Delete old code, tables, jobs and access. Track "old lines deleted" beside "new features moved".

## Decisions

| Interception point | Choose when |
|---|---|
| URL path in the proxy | Pages or endpoints map cleanly to capabilities |
| Branch inside the old code (branch by abstraction) | The seam is internal, with no route of its own |
| Event or queue consumer | Batch and integration work |
| Embedded component in the old page | One screen mixes several capabilities |

Rollback stays possible as long as the old side still receives the data. When you stop feeding it, the switch has become final; note that date.

## Pitfalls

- **Scope growth.** Each slice acquires a redesign. Rule: same behaviour first, improvements as a separate release. Otherwise comparisons are meaningless.
- **Continued feature work in the old system** for areas already in motion. Freeze per slice, with an agreed date, and keep the freeze short.
- **Session split.** Two login states produce loops and random logouts. Share the identity first, by one provider or a token both sides accept.
- **Mirrored writes with effects.** Shadow traffic that sends real emails or charges. Mirror reads, and stub outbound calls for the rest.
- **The proxy becomes permanent** and collects rewrite rules nobody understands. Give each rule an owner and removal date.
- **Reports and spreadsheets** that connect directly to the old database are found on the day it is switched off. Check its connection log by user and host early.

## Verify

- For each slice: difference rate on mirrored traffic is below the agreed level across a full business cycle, including month-end.
- Practise returning a cohort to the old side, with data created on the new side still present.
- Before shutdown, block access to the old system for two weeks without deleting it, and watch who complains.
- Report remaining old traffic as a percentage each month. Two flat months mean the programme needs a decision.

## References

- [Strangler Fig Application, Martin Fowler](https://martinfowler.com/bliki/StranglerFigApplication.html)
- [Patterns of legacy displacement](https://martinfowler.com/articles/patterns-legacy-displacement/)
- [Branch by Abstraction](https://martinfowler.com/bliki/BranchByAbstraction.html)
- [Azure Architecture Center: Strangler Fig pattern](https://learn.microsoft.com/en-us/azure/architecture/patterns/strangler-fig)
