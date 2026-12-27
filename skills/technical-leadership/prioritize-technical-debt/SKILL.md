---
name: prioritize-technical-debt
description: Rank technical debt by the time it costs each month against the cost to remove it, using churn, incident and ticket data. Use when engineers ask for a refactoring sprint, product rejects debt work as invisible, the debt backlog has hundreds of entries, or a messy module sparks argument. Not for choosing between rewriting and refactoring one system; see decide-rewrite-versus-refactor.
license: MIT
metadata:
  subcategory: decisions
  technologies: any, git
  stage: maintain
  level: senior
  environment: any
  tools: git
  outputs: debt ledger with payback, ranked proposal
  related: decide-rewrite-versus-refactor, characterize-legacy-code-before-change, refactor-tightly-coupled-modules, plan-quarterly-engineering-roadmap, use-engineering-metrics-responsibly
  version: '1.0'
  provenance: original
---

# Prioritise technical debt

End state: a ledger of about ten items, each with a monthly cost, a removal cost and a payback period, and an explicit list of ugly code you will leave alone.

## Discover

Debt in code nobody touches charges no interest. Start from change frequency:

```bash
git log --since="12 months ago" --no-merges --format= --name-only \
  | grep -v -e '^$' -e 'lock' -e 'generated' | sort | uniq -c | sort -rn | head -40
```

Then repeat for bug fixes only, adapting the pattern to your commit style:

```bash
git log --since="12 months ago" --no-merges -i -E --grep='fix|bug|hotfix|revert' \
  --format= --name-only | grep -v '^$' | sort | uniq -c | sort -rn | head -40
```

Files high on both lists are candidates. Overlay incident records and support tickets, and ask each engineer, "Which part made last month's work slower, and by how many hours?"

## Workflow

1. **Write each item as a cost, not a judgement:** "Adding a payment method takes 9 days; the comparable change in invoicing takes 3." Not "billing is a mess".
2. **Estimate the monthly interest:**

   ```text
   Item: payment adapter has no seam for new providers
   Extra time per change: 6 days     Changes per month: 0.5     = 3.0 days
   Incident and support time: 1.5 days/month
   Interest = 4.5 days/month         Principal = 25 days (P80)
   Payback = 25 / 4.5 = 5.6 months
   Evidence: tickets A, B, C; incidents 41, 57
   Planned work touching it: two providers in Q3
   ```

3. **Forecast changes from the roadmap,** not only from history. Interest exists only if future work goes there.
4. **Handle hazard items separately:** unsupported runtime, unpatched dependency, untested restore. They have probability and impact rather than monthly interest, and usually a hard date.
5. **Slice the top items** so each slice yields a saving by itself. If payback arrives only at 100%, risk is concentrated at the end.
6. **Attach the work to a feature when possible.** "Provider two costs 9 days, or 11 days including the seam, and provider three then costs 3."
7. **Present three lines to product:** what gets faster, by how much, when it breaks even. Request a decision on named items, not a percentage of capacity.
8. **Recalculate quarterly** and delete entries untouched for a year.

## Decisions

| Payback and activity | Action |
|---|---|
| Under 3 months, area is on the roadmap | Do it before the feature |
| 3-9 months | Schedule a slice, measure, continue or stop |
| Over 12 months | Leave it, unless it is a hazard |
| Area scheduled for removal | Contain it; add tests at the edge only |

These cut-offs are starting points. Shorten them when the product's direction is uncertain.

## Pitfalls

- **A fixed 20% allocation with no ranking.** It gets spent on whatever annoys the loudest engineer, and nobody can show a result.
- **Complexity scores as priority.** Static analysis finds hard code, not costly code. Use it only within the churn list.
- **Renames, formatting and lockfiles inflating churn.** Exclude bulk commits before believing the top ten.
- **A dedicated debt sprint.** It ends with half-finished restructurings, which become new debt.

## Verify

- Two engineers estimate interest separately for the top three; if results differ by more than 2x, collect ticket data before proposing.
- After each fix, time the next two comparable changes against the predicted saving.
- The published list has a "will not fix" section with reasons.
- Someone from product can retell the case for item one unaided.

## References

- [Technical debt quadrant](https://martinfowler.com/bliki/TechnicalDebtQuadrant.html)
- [Is high quality software worth the cost?](https://martinfowler.com/articles/is-quality-worth-cost.html)
- [git-log](https://git-scm.com/docs/git-log)
