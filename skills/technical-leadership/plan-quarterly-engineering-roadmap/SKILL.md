---
name: plan-quarterly-engineering-roadmap
description: Build a quarterly roadmap from measured capacity, a ranked list with a visible cutline, and a pre-agreed order for dropping work. Use when every quarter ends with half the plan undone, everything is priority one, on-call and support eat the schedule, or leadership asks what fits. Not for sizing one project; see estimate-work-with-ranges-and-risk.
license: MIT
metadata:
  subcategory: planning
  technologies: any
  stage: design
  level: senior
  environment: any
  tools: none
  outputs: capacity worksheet, ranked roadmap with cutline, scope-change log
  related: estimate-work-with-ranges-and-risk, manage-cross-team-dependencies, prioritize-technical-debt, write-engineering-strategy, maintain-engineering-risk-register
  version: '1.0'
  provenance: original
---

# Plan a quarterly engineering roadmap

End state: one page showing what will finish, what will not start, the arithmetic behind the line between them, and what gets cut first when something goes wrong.

## Discover

- Take the last two quarters and compute `finished planned engineer-weeks / planned engineer-weeks`. This is your delivery ratio. It beats any fresh optimism, so use it as the correction factor.
- Classify where time actually went: planned, unplanned product asks, incidents, support, carry-over. A 20-minute team exercise over merged pull requests and tickets is accurate enough.
- Ask each requester: "What happens if this lands a quarter later?" "Nothing much" is a ranking.

## Workflow

1. **Compute capacity from people, not from ambition.**

   ```text
   6 engineers x 13 weeks                       78 engineer-weeks
   - leave and public holidays                  -8
   - on-call, 1 person/week, no project work   -13
   - interviews, support, reviews elsewhere     -6
   = available                                  51
   x delivery ratio from the last 2 quarters   0.75
   = plannable                                  38
   ```

   In this example half the nominal quarter is gone before the first feature.
2. **Subtract obligations first:** carry-over at its re-estimated remaining cost, compliance dates, end-of-life upgrades, work promised to other teams.
3. **Express each candidate as an outcome with a finish test,** then a P50 and P80 estimate. Plan commitments at P80.
4. **Rank in one list.** Bands of "P0" invite everything into the top band. A strict order forces the conversation.
5. **Draw the cutline** where cumulative P80 reaches plannable capacity. Publish the items under it by name, with the requester told directly.
6. **Limit concurrency.** With six engineers, three simultaneous projects is typically the ceiling; one person per project removes review and cover.
7. **Write the drop order now:** "If we lose three weeks, item 5 goes, then the reporting half of item 3." Agreeing mid-crisis takes longer.
8. **Hold a mid-quarter checkpoint at week 6.** Later than that, stopped work frees nothing useful.

## Decisions

| Signal | Response |
|---|---|
| New urgent request | It names the item it displaces; log both |
| Unplanned work above 30% for two quarters | Reserve that share explicitly, and fund a fix for its top cause |
| An item needs another team | Commit only with their written acceptance |
| An item cannot be sized | Schedule a one-week spike, not the project |

## Pitfalls

- **Planning at 100% and calling the overflow "stretch".** Stretch items get started, then steal finishing effort from committed ones. Allow a start only when a committed item is done.
- **Hiring counted at full value.** A start in week 5 often contributes little this quarter and costs a colleague's time. Count newcomers as zero until evidence says otherwise.
- **Carry-over listed at its original percentage.** "90% done" regularly hides rollout, migration and cleanup.
- **Specialist bottleneck.** Totals fit while one database expert is needed for 20 of 13 weeks. Check capacity per scarce skill as well.

## Verify

- Sum of committed P80 estimates is no greater than plannable capacity, overall and for each scarce skill.
- Each stakeholder can state one thing they asked for that is not happening.
- At quarter end, calculate the delivery ratio again and record it for the next worksheet.
- The scope-change log explains every difference between the opening and closing lists.

## References

- [Shape Up: set boundaries](https://basecamp.com/shapeup/1.2-chapter-03)
- [Google SRE: being on-call](https://sre.google/sre-book/being-on-call/)
