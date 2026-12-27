---
name: operate-error-budget-policies
description: Write and run an error budget policy that says who does what when a service overspends, including release restrictions, exemptions and escalation. Use when SLOs exist but missing them changes nothing, when product and engineering argue about freezing releases, or when one incident eats the whole month. Not for choosing the objective (define-slis-and-slos).
license: MIT
metadata:
  subcategory: objectives
  technologies: any
  stage: operate
  level: staff
  environment: any
  tools: slo dashboard, deployment pipeline
  outputs: signed error budget policy, monthly budget review, release gate
  related: define-slis-and-slos, write-burn-rate-alerts, write-blameless-postmortems, plan-deployment-rollbacks
  version: '1.0'
  provenance: original
---

# Operate error budget policies

End state: a one-page policy, agreed before it is needed by the people who control the roadmap, whose triggers are computed automatically and whose consequences have been carried out at least once.

## Workflow

1. **Get the signature first.** The policy needs the engineering manager, the product owner and whoever can overrule both. If product will not agree that some level of unreliability outranks features, the target is wrong: lower it until they would.
2. **Define triggers on consumption, not on "SLO missed".** Waiting for 100% spent leaves nothing to act with.

   | Remaining over the rolling window | Action | Owner |
   |---|---|---|
   | More than 50% | Ship normally; use budget for risky migrations and fault injection | Team |
   | 50% to 10% | Riskier changes need a canary and a tested rollback | Tech lead |
   | Under 10% | Next sprint's top item is the largest budget consumer | Eng manager |
   | Exhausted | Only reliability fixes, security fixes and legally required changes ship | Eng manager, escalates to director |
   | One incident over 20% | Postmortem required with one prioritised prevention item | Incident lead |

   Treat the percentages as starting values and adjust them after two quarters.
3. **State the exemptions in the text.** Decide now how to treat a cloud-provider outage, load from an internal team exceeding its agreed quota, and planned maintenance. The usual fair rule: the event still counts in the measurement, because users felt it, but the freeze falls on the team able to fix it.
4. **Define the exit.** With a rolling 28-day window an incident keeps the budget negative until it ages out, so a strict freeze can last four weeks after the fix shipped. Allow early release when the cause is fixed, the fix is verified and burn has stayed below 1x for an agreed period.
5. **Automate the check, keep the override human.** The pipeline queries remaining budget and requires a named approver with a reason when it is spent. Never block the rollback path or the hotfix path on it.
6. **Review monthly in 20 minutes**: consumption by cause (deploys, dependency, capacity, unknown), overrides used, and whether the target still fits.

Remaining budget, given 28-day good and valid counts, for a 99.9% objective:

```text
remaining = 1 - ((valid - good) / valid) / (1 - 0.999)
```

## Pitfalls

- **Freezing everything.** Halting deploys also halts the reliability fixes and lets a large, risky batch accumulate. Restrict by change type and keep releases small.
- **Budget that is never spent.** Three quarters at 95% remaining means the target is loose, or the team is paying for reliability nobody asked for. Tighten it or take more risk.
- **Punishing the team that measures.** If only SLO-owning services can be frozen, others learn not to define SLOs. Apply a default policy to every tier-1 service.
- **Silent corruption of the metric.** Teams under a freeze reclassify errors as "invalid". Changes to SLI filters need the same review as changes to the policy.
- **Shared-platform outages charged to everyone.** Forty product teams frozen for one database incident fixes nothing; charge the platform team and exempt the rest.

## Verify

- Run a tabletop using the last bad month: follow the text literally and check that two readers reach the same action.
- Confirm that the gate asks for approval when a staging budget is forced negative, and that a rollback still goes through unprompted.
- After one quarter, count overrides. More than a couple per service means the policy is decorative.

## References

- [Google SRE Workbook: example error budget policy](https://sre.google/workbook/error-budget-policy/)
- [Google SRE Workbook: Implementing SLOs](https://sre.google/workbook/implementing-slos/)
