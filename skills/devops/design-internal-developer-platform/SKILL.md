---
name: design-internal-developer-platform
description: Decide what an internal developer platform should offer, in which order and through which interface, using evidence from delivery teams. Use when starting a platform team, tickets to the infrastructure group block delivery, an existing platform has low adoption, or leadership asks for a developer portal. Not for running the portal software; see operate-service-catalog-with-backstage.
license: MIT
metadata:
  subcategory: platform
  technologies: any
  stage: design
  level: staff
  environment: organisation
  tools: none
  outputs: platform charter, capability roadmap, adoption and outcome measures
  related: build-golden-path-templates, operate-service-catalog-with-backstage, define-ownership-boundaries, use-engineering-metrics-responsibly, analyze-build-versus-buy
  version: '1.0'
  provenance: original
---

# Design an internal developer platform

End state: the platform removes named, measured waits from delivery teams, teams choose it because it is quicker, and each capability has an owner who runs it as a product.

## Discover

- **Follow three recent changes from commit to production** and one new service from idea to first request. Note every handover, ticket and wait. The longest wait, not the most interesting technology, is the first capability.
- **Count tickets to the infrastructure group by type** for one quarter. Five types usually cover most of the volume, and each is a self-service candidate.
- **Find the unofficial platforms.** Scripts copied among teams show real demand and tested interfaces.

## Workflow

1. **Name the users and the job.** "Backend team ships a stateless HTTP service with a database" is a usable scope. "Developers" is not.
2. **Write the charter on one page**: users, what is offered, what is explicitly not, support hours, and the boundary of responsibility at 3 a.m.
3. **Start with the thinnest version**, which can be a documented, supported path with a template and a chat channel. Automate a step once it has been done by hand several times and its shape is stable.
4. **Provide one contract, several interfaces.** Define a declarative interface (a file in the repository, or a custom resource) first. Portal, CLI and pipeline are then clients of it. If the portal is the only way in, nothing can be reviewed or automated.
5. **Choose the abstraction level by asking what a team must know when it breaks.** Hide things that they never need in an incident; expose limits, dependencies and logs.
6. **Offer a supported exit.** A team can leave the path and take on the operational duties in writing. This keeps the platform honest and shows where it falls short.
7. **Migrate one willing team completely**, including on-call, before inviting the second.
8. **Run it as a product**: roadmap, changelog, deprecation periods, and an SLO on the platform itself.

## Decisions

| Situation | Direction |
|---|---|
| Fewer than about five teams | Shared templates and a good managed cloud service; a dedicated platform team costs more than it saves |
| Kubernetes knowledge is the bottleneck | Hide it behind a workload definition, or use a managed container service rather than training everybody |
| Teams have very different stacks | Standardise delivery, identity and observability first; leave runtimes alone |
| A commercial product covers 80% | Buy, and spend your people on the integration nobody else can write |

## Pitfalls

- **Mandate before value.** Forced adoption hides poor usability, and teams satisfy the rule while keeping their old pipeline.
- **A portal placed on top of ticket queues.** The button opens the same ticket, so the wait is unchanged and now there is also a portal to maintain.
- **Leaky wrappers.** A thin wrapper over Terraform or Helm that lacks one field forces teams to learn both layers. Allow a pass-through or do not wrap.
- **The platform becomes the new bottleneck** when each unusual request needs a platform engineer. Accept contributions from other teams, with review.
- **Upgrades are left to users.** If a security fix requires 80 pull requests by 80 teams, you built templates, not a platform.
- **Measuring logins or services created** rewards activity. Measure the waits you set out to remove.

## Verify

- Time from request to running service in production for a new team, observed rather than asked, before and after.
- Share of eligible services on the path *by choice*, and the reasons given by those who left.
- Ticket volume of the targeted types falls; other types do not rise in return.
- Delivery metrics (lead time, change failure rate, recovery time) by team as a trend, never as a ranking.
- An outage of the platform control plane does not stop running workloads. Test it.

## References

- [CNCF Platforms white paper](https://tag-app-delivery.cncf.io/whitepapers/platforms/)
- [CNCF Platform engineering maturity model](https://tag-app-delivery.cncf.io/whitepapers/platform-eng-maturity-model/)
- [DORA on platform engineering](https://dora.dev/capabilities/platform-engineering/)
