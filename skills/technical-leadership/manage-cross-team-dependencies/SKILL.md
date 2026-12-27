---
name: manage-cross-team-dependencies
description: Track what you need from other teams in a register with acceptance tests, needed-by dates, fallbacks and an escalation date computed in advance. Use when a project is blocked waiting on another team, a promised API slipped without warning, or status says "on track" until the week it is due. Not for choosing workstreams; see decompose-multi-team-projects.
license: MIT
metadata:
  subcategory: planning
  technologies: any
  stage: operate
  level: senior
  environment: any
  tools: none
  outputs: dependency register, escalation note
  related: decompose-multi-team-projects, maintain-engineering-risk-register, lead-without-authority, define-data-contracts-between-teams, write-consumer-driven-contract-tests
  version: '1.0'
  provenance: original
---

# Manage cross-team dependencies

End state: for every external need you know the person who agreed, the evidence it is progressing, and the day on which you will switch to plan B without debate.

## Discover

- Multiply before trusting a plan. Five independent dependencies, each 90% likely to land on time, all land together about 59% of the time. Removing one helps more than chasing all five.
- Check whether each request exists in the *provider's* tracker with an assignee. A yes in a meeting and an item in your board are both worthless to their planning.
- Look at the provider's last few commitments to others. Typical slip is your padding.

## Workflow

1. **Try to delete it first.** Contribute the change to their repository yourself, use an existing interface, ship without it behind a flag, or duplicate a small piece knowingly.
2. **Record what remains:**

   ```text
   Need: token introspection returns tenant_id
   Accepted by: NAME (engineer), NAME (manager)   Their ticket: LINK
   Done when: our contract test passes against their staging
   Needed by: 14 May        (our work starts 15 May)
   Fallback: look up tenant from our cache; costs 8 working days
   Decide by: 1 May         (needed-by minus fallback cost, minus slack)
   Next evidence: schema merged, 17 April
   Confidence: 60%, was 80% last week
   ```

3. **Compute "decide by" when creating the row.** Once that date passes, the fallback no longer fits, and escalation can only assign blame.
4. **Ask for intermediate evidence, not status.** A merged schema, a stub, or a staging deployment roughly every two weeks. "Going well" resets nothing.
5. **Agree the change rule:** the provider tells you within one working day of learning that the date moved. Thank them when they do, or the next warning comes late.
6. **Review weekly in ten minutes,** only rows where confidence fell or evidence is overdue.
7. **Escalate jointly.** Send one note, written with your counterpart, to the lowest manager above both teams.

   ```text
   Decision needed by 1 May: identity ships X, or we build the fallback (8 days, removed in Q3).
   Why now: identity's two engineers moved to the audit deadline.
   We both recommend: the fallback. Cost of no decision: launch moves from 2 June to 16 June.
   ```

## Decisions

| Provider situation | Move |
|---|---|
| Willing, no capacity | Offer an engineer, with their reviewer time agreed |
| Capacity, but it ranks low for them | Trade, or have the shared manager rank it |
| Many teams ask them for the same thing | It needs a product, not tickets; push for self-service |
| Repeated slips on a critical path | Take the fallback now |

## Pitfalls

- **"Needed by" set to the launch date.** You need it before your integration work, not on release day.
- **Delivered but unusable.** The endpoint exists, with wrong auth scopes or a rate limit of 10/s. Acceptance must include permission, quota and environment.
- **Private padding.** Telling the provider an earlier false date works once.
- **Incoming dependencies omitted.** Others wait on you as well; the same register should list them.

## Verify

- Every row shows an accepted provider ticket and a runnable acceptance check.
- No row is past its decide-by date without a recorded choice.
- Compare promised and actual dates per provider at project close, and feed the slip into the next plan.
- Ask one provider engineer when you need the work and why. A wrong answer means the register is only yours.

## References

- [Software Engineering at Google: leading a team](https://abseil.io/resources/swe-book/html/ch05.html)
- [Team Topologies interaction modes](https://teamtopologies.com/key-concepts)
