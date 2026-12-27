---
name: merge-microservices-back
description: Recognise services that should be one and combine their code, data and operations without changing behaviour. Use when services always deploy together, when a feature needs pull requests in four repositories, when a small team runs more services than people, when chatty calls dominate latency, or when a distributed transaction exists only because of the split. Not for deciding the overall style of a new system; see decide-monolith-versus-microservices.
license: MIT
metadata:
  subcategory: evolution
  technologies: any, kubernetes, postgresql
  stage: migrate
  level: senior
  environment: distributed system
  tools: git, tracing, sql client
  outputs: merge candidate list, merge plan, combined service, decommissioned components
  related: decide-monolith-versus-microservices, structure-modular-monolith, extract-service-from-monolith, break-circular-dependencies, reduce-cloud-costs-systematically
  version: '1.0'
  provenance: original
---

# Merge microservices back

End state: the chosen services run as modules of one deployable, their clients did not notice, and the old pipelines, databases, dashboards and alerts are gone.

## Pick candidates by evidence

| Signal | Where to measure |
|---|---|
| Released within an hour of each other in most releases | Deployment log |
| One ticket, pull requests in both repositories | Issue key in commits |
| More than half of A's traffic comes from B, many calls per request | Traces |
| Same team on call for both | Ownership file |
| Saga or reconciliation job between them | Code, incident list |
| Both must be up for either to be useful | Past incidents |

Four or more signals: merge. Keep them apart if they differ in compliance scope, runtime, resource profile (one needs GPUs or 64 GB), or if a different team owns one of them.

Start with the pair that has the most signals and the fewest outside clients. Merge two, live with the result for a few weeks, then continue.

## Workflow

1. **Bring the code into one repository** with history (`git subtree add`, or `git filter-repo` into a subdirectory first), still building two artifacts. Align framework and library versions here, since this is where most of the effort goes and each upgrade can ship separately.
2. **Build one artifact, deployed twice.** The same image runs as A or B by a start parameter. Conflicts between configuration keys, ports, metric names, migrations and global state appear now, while routing is still unchanged.
3. **Route all traffic to one deployment**, with the external paths of both preserved. Keep A's hostname as an alias until its access log is empty.
4. **Replace network calls by in-process calls through the same interface.** Keep the interface: it is the module boundary, and stops the merged code from dissolving into itself.
5. **Merge data last.** Move B's tables into A's database as a separate schema. Only then join transactions, and delete the saga or reconciliation job that the split required. This is the actual payoff.
6. **Remove** pipelines, secrets, service accounts, DNS names, alerts, queues and dashboards of the retired service.

## Behaviour that changes when the network disappears

- **Copies become references.** A response object was the caller's own; an in-process result may be shared and mutated. Return immutable values.
- **Timeouts, retries and circuit breakers vanish.** A slow function now blocks the caller's thread without limit. Keep a deadline for anything doing I/O.
- **Exceptions replace status codes.** Code that treated 404 as "none" now receives an exception or null.
- **Transactions may join by accident.** With a framework's default propagation, the inner code takes part in the outer transaction, so its failure rolls back both. Decide per call.
- **Pools are shared.** Two services with 20 connections each do not automatically work with 20. Recalculate, and give batch work its own pool.

## Pitfalls

- **Blast radius grows.** A memory leak in B now restarts A. Fix known instabilities before merging, or run separate deployments of the common image.
- **Combined permissions.** The merged process holds both sets of credentials. Review whether that breaks least privilege.
- **Events between the two** continue through the broker after the merge. Convert to in-process ones only when no third party listens.
- **Merging as a rewrite.** Do not tidy the domain model at the same time.

## Verify

- Replay recorded requests for both old APIs against the merged service and compare status, body and headers.
- Compare p95 latency, monthly cost and number of pull requests per feature before and after. They were the reason to merge.
- Restart the merged service under load, and confirm that startup and shutdown stay within the probe limits of the stricter predecessor.

## Rollback

Through step 4, route back to the separate deployments, which still exist. After the tables have moved, returning needs replication in the other direction, so hold that step until the merged service has run through a peak period.

## References

- [Prime Video on consolidating a monitoring service](https://www.primevideotech.com/video-streaming/scaling-up-the-prime-video-audio-video-monitoring-service-and-reducing-costs-by-90)
- [Monolith First, Martin Fowler](https://martinfowler.com/bliki/MonolithFirst.html)
- [git-subtree documentation](https://github.com/git/git/blob/master/contrib/subtree/git-subtree.adoc)
