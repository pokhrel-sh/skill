---
name: decompose-multi-team-projects
description: Split a project across teams into workstreams with explicit interface contracts, an early end-to-end integration milestone and one accountable lead. Use when an initiative needs three or more teams, integration is scheduled for the last month, or each team reports green while the whole does not work. Not for slicing one team's feature; see decompose-features-into-shippable-slices.
license: MIT
metadata:
  subcategory: planning
  technologies: any
  stage: design
  level: staff
  environment: any
  tools: none
  outputs: workstream map, interface contract list, milestone plan
  related: decompose-features-into-shippable-slices, manage-cross-team-dependencies, identify-service-boundaries-with-bounded-contexts, write-technical-design-docs, maintain-engineering-risk-register
  version: '1.0'
  provenance: original
---

# Decompose a multi-team project

End state: each team can work for several weeks without a meeting with another team, and a thin version of the whole runs end to end before a third of the schedule is spent.

## Discover

- Trace one real user action through every system it will touch. Record the owning team at each hop. This trace, not the org chart, is the source of the workstreams.
- For each handoff, ask both sides separately what they expect to send or receive. Mismatched answers are the project's real risk list.
- Find the existing constraints: mobile store release lag, freeze periods, a data team's backfill time.

## Workflow

1. **Count the interfaces between proposed workstreams.** Redraw the cut until each stream has at most two or three. If two streams share more than that, they are one stream with two managers.
2. **Write a contract per interface before estimating:**

   ```text
   Interface: checkout -> payments authorisation
   Provider / consumer owner:  NAME / NAME
   Shape: link to schema, version
   Failure behaviour: timeout 2 s; "unknown" is a legal result; consumer reconciles
   Volume and latency: 300/s peak, p99 400 ms
   Stub available: DATE    Real endpoint in staging: DATE
   Change rule: both owners approve; additive only after M1
   ```

3. **Make milestone 1 a walking skeleton:** one path, one currency, one platform, fake where needed, deployed to a production-like environment. Target no later than 30% of the calendar.
4. **Order later milestones by uncertainty retired,** hardest integration first. Easy streams started early produce comforting status and no information.
5. **Phrase every milestone as something a sceptic can watch:** "A test card is charged from the Android build in staging and shows in the ledger." "Backend 80% complete" cannot be observed.
6. **Name one project lead** with authority to reorder work across streams, plus one technical owner for the contracts. Two co-leads must have a written split.
7. **Compute the critical path** from contracts and milestones. State which stream can slip, and by how many days, without moving the end date.
8. **Assign the gaps:** data migration, load testing, support training, feature removal, cost. They belong to nobody by default.

## Decisions

- Split by *vertical capability* when teams can each ship a user-visible part alone.
- Split by *layer* only when a platform team serves several consumers and its interface is already stable.
- When one interface changes weekly, temporarily place both sides in one working group instead of tightening the process.

## Pitfalls

- **Green streams, red project.** Per-stream status measures effort inside a boundary; failures live between boundaries. Report on interfaces and milestones only.
- **Stubs that always succeed.** Consumers then meet timeouts and partial results in the final weeks. Make stubs return the documented failures.
- **Equal slices for fairness.** Giving each team a similar share creates interfaces the design never needed.
- **The end-loaded test phase.** If the plan contains a box called "integration", steps 3 and 4 were skipped.

## Verify

- Ask each stream lead, separately, for their next inbound dependency and date. Compare with the provider's answer.
- Run the skeleton daily from milestone 1 and publish pass or fail; it is the headline status.
- Pick any requirement and point to exactly one accountable stream.
- Delay the riskiest interface by two weeks on paper and check which milestone moves. If nobody can say, the critical path is not known.

## References

- [Shape Up: show progress with scopes](https://basecamp.com/shapeup/3.4-chapter-13)
- [GitLab: directly responsible individuals](https://handbook.gitlab.com/handbook/people-group/directly-responsible-individuals/)
- [Conway, How do committees invent?](https://www.melconway.com/Home/Committees_Paper.html)
