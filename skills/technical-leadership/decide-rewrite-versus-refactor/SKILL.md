---
name: decide-rewrite-versus-refactor
description: Decide whether to rewrite, incrementally replace, refactor or leave a system, using catch-up arithmetic, usage data and stop conditions. Use when engineers push for a rewrite, a rewrite in progress keeps slipping, or a legacy system blocks features. Not for the replacement mechanics (migrate-with-strangler-fig) or ranking many debt items (prioritize-technical-debt).
license: MIT
metadata:
  subcategory: decisions
  technologies: any
  stage: discover
  level: staff
  environment: any
  tools: git
  outputs: decision memo, catch-up estimate, stop conditions
  related: migrate-with-strangler-fig, prioritize-technical-debt, characterize-legacy-code-before-change, extract-service-from-monolith, plan-large-scale-migrations
  version: '1.0'
  provenance: original
---

# Decide between a rewrite and a refactor

End state: a memo naming the option, the evidence that rules out cheaper ones, and the date and measurement at which the work will be stopped.

## Discover

- Ask what is impossible today, then demand an example ticket. "Hard to read" describes the reader's position; "cannot hold two currencies per order" describes the system.
- Measure usage: endpoints, screens, reports and jobs called over 13 months, if logs allow, so annual processes are included. Unused capability is the largest available saving.
- Count behaviours nobody documented. Sample 20 odd-looking conditionals and trace them with `git log -S 'EXPRESSION' -- PATH`. The share that turns out to be bug fixes or legal rules estimates how much knowledge a rewrite would discard.
- List who still understands the system, and whether they would join the replacement team.

## Workflow

1. **Frame four options:** leave and contain, refactor in place, replace piece by piece behind a facade, full rewrite with a cutover. A two-option debate omits the usual winner, which is the third.
2. **Do the catch-up arithmetic.** With backlog B of capabilities to rebuild, rebuild rate r, and growth g in the old system, time to parity is `B / (r - g)`.

   ```text
   B = 120 capabilities, r = 8/month, g = 3/month
   120 / (8 - 3) = 24 months, not the 15 the team quoted
   Drop 40 unused ones: 80 / 5 = 16 months
   Freeze the old system: 80 / 8 = 10 months, if the business accepts it
   ```

3. **Price the overlap:** two systems on call, data synchronised both ways, each urgent fix made twice.
4. **Test the hardest slice.** Spend 3-4 weeks putting the ugliest real capability into production by each contending route. Compare elapsed time and defects with the estimate, then scale r.
5. **Set stop conditions before funding:** "If no production traffic is served by month 4, or r is under 5/month at month 6, revert to refactoring."
6. **Write the memo** with the option, B/r/g and their sources, what gets dropped, stop conditions, and who can call a freeze.

## Decisions

| Finding | Option |
|---|---|
| Stable, rarely changed, still supported | Leave; wrap with an interface and tests |
| Structure is poor but runtime and data model are sound | Refactor in place |
| Core data model or runtime is wrong, seams exist | Incremental replacement |
| Runtime or licence ends, no seams, scope is small enough for one team in a few months | Rewrite |
| g is close to r | No rewrite until the old system is frozen or the scope is cut |

## Pitfalls

- **"Same features, new technology."** Feature parity obliges you to specify forgotten behaviour, delivers nothing new, and forces one large cutover.
- **The strongest engineers move to the new system.** The old one, still earning all the revenue, decays and raises g through emergency work.
- **Refactoring without a purpose.** It fails just as quietly. Tie each step to a ticket it makes cheaper.
- **Data migration treated as the last step.** Old records violate the new model's rules. Load a full production copy, suitably protected, in the first month.
- **Blaming the language.** If the same team, deadlines and review habits remain, expect the same structure again.

## Verify

- A sceptic outside the team recomputes parity from your B, r and g sources.
- The trial slice ran in production, not in a demonstration.
- Business owners signed the list of dropped capabilities by name.
- Recompute r and g monthly; publish the parity date, and compare it with the stop conditions.

## References

- [Patterns of legacy displacement](https://martinfowler.com/articles/patterns-legacy-displacement/)
- [Things you should never do, part I](https://www.joelonsoftware.com/2000/04/06/things-you-should-never-do-part-i/)
- [git-log pickaxe search](https://git-scm.com/docs/git-log#Documentation/git-log.txt--Sstring)
