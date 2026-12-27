---
name: estimate-work-with-ranges-and-risk
description: Produce delivery estimates as ranges with stated confidence, named risks and a re-forecast trigger, using past cycle times where they exist. Use when asked "how long will this take", when a single-number estimate became a commitment, when projects slip at 90% done, or when a deadline must be checked against scope. Not for company-level planning; see plan-quarterly-engineering-roadmap.
license: MIT
metadata:
  subcategory: discovery
  technologies: any
  stage: discover
  level: mid
  environment: any
  tools: issue tracker, python
  outputs: range estimate with confidence, risk list, re-forecast trigger
  related: decompose-features-into-shippable-slices, run-time-boxed-technical-spikes, plan-quarterly-engineering-roadmap, maintain-engineering-risk-register
  version: '1.0'
  provenance: original
---

# Estimate work with ranges and risk

End state: an answer in the form "50% by date A, 85% by date B, assuming C", plus the event that would make you change it.

## Discover

- Ask what the estimate decides. "Should we start?" needs an order of magnitude in ten minutes. "Can we announce at the conference?" needs the 85% or 95% date.
- Export finished items: start and finish dates, not points. Elapsed cycle time already includes review queues, interrupts and holidays, which effort guesses leave out.
- Find one completed project of similar shape and use its actual duration as the anchor before listing any tasks.

## Workflow

1. **Break down until items look like past items**, typically one to three days each. Anything you cannot break down is a risk to list, not a number to invent.
2. **Forecast from throughput when you have about 10 or more recent weeks of stable team data.** Resample history instead of adding up guesses:

   ```python
   import random
   weekly_done = [3, 5, 2, 0, 6, 4, 3, 1, 5, 4]   # finished items per week, zeros included
   def weeks(n_items):
       left, w = n_items, 0
       while left > 0:
           left -= random.choice(weekly_done); w += 1
       return w
   runs = sorted(weeks(random.randint(28, 40)) for _ in range(10_000))
   print("p50", runs[5000], "p85", runs[8500])
   ```

   The random item count models scope growth. Take that range from how much earlier projects grew.
3. **Without history, estimate low and high per item** so that you would be surprised to land outside. If the ratio high/low exceeds about 4, the item needs a spike before it belongs in any plan.
4. **Keep discrete risks separate from the range.** "20% chance the vendor lacks SSO, costs 3 weeks" should be stated, since averaging it to 0.6 weeks describes an outcome that never occurs.
5. **Add the work outside the code**: review, migration rehearsal, security sign-off, rollout soak, documentation, and removing the old path.
6. **State assumptions and the trigger**: "Re-forecast after slice 2, or if the API contract is not agreed by the 14th."

## Decisions

- Date fixed: vary scope. Order slices so that those past the p85 line are the ones to drop, and agree on that now.
- Scope fixed: give p85 externally and p50 internally.
- Asked on the spot: give a range at least 4x wide and a time when you will narrow it.
- More people offered: it helps only if independent slices exist; on a late project the ramp-up costs come first.

## Pitfalls

- **Summing the likely values.** Durations are right-skewed, so the total of the most-likely guesses is an optimistic date. Summing worst cases is absurdly pessimistic. Simulate.
- **Dropping zero weeks** from history (incidents, holidays) removes the very variance the forecast needs.
- **Dependencies between items.** Resampling assumes they can proceed in any order. One long chain is bounded by its path length no matter what throughput says.
- **Negotiated estimates.** If pressure changed the number but not the scope, only the reporting changed. Keep the original in writing.
- **Percent complete.** It is a feeling. Report items finished and items discovered since last week; when discovered keeps pace with finished, the date is moving.

## Verify

- Backtest: run the forecast on data up to a past date and check whether reality landed inside the 85% bound.
- Over several projects, about 85% should finish by their p85 date. If all of them do, you are padding.
- Everyone quoting the date also quotes its confidence.

## References

- [NASA cost estimating handbook](https://www.nasa.gov/ocfo/ppc-corner/nasa-cost-estimating-handbook-ceh/)
- [Python random module](https://docs.python.org/3/library/random.html)
