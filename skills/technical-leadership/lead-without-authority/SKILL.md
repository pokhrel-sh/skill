---
name: lead-without-authority
description: Get teams you do not manage to commit work, using a stakeholder map, a one-page ask priced in their terms, private pre-reads and a small reversible first step. Use when you own an outcome but not the people, other teams agree in meetings and then do nothing, or a cross-cutting proposal keeps stalling. Not for tracking agreed work; see manage-cross-team-dependencies.
license: MIT
metadata:
  subcategory: people
  technologies: any
  stage: operate
  level: staff
  environment: any
  tools: none
  outputs: stakeholder map, one-page ask, commitment log
  related: manage-cross-team-dependencies, run-rfc-process, write-technical-design-docs, plan-large-scale-migrations, give-actionable-engineering-feedback
  version: '1.0'
  provenance: original
---

# Lead without authority

End state: each team whose work you need has a named person, a dated item in their own plan, and a reason of their own for doing it.

## Discover

- Check the mandate first. Ask the sponsor, "If team X declines, will you rank this above their current goal?" A no means that you have an interest, not a mandate, so shrink the ask or change the sponsor's mind.
- Read each team's current goals and last few incidents before speaking to them. Your request must connect to something already there.
- Look for earlier attempts and who they burned.

## Workflow

1. **Map people by what they control:**

   ```text
   Name | Controls | Current goal | Cost of our ask to them | Gain to them | Stance -> needed | Next step
   R.   | mobile backlog | crash rate < 0.3% | 6 eng-days | traces for slow start | neutral -> commit | pre-read Tue
   ```

   Needed stance differs by row. You need commitment from the people doing work, and only absence of objection from most others. Do not spend effort turning tolerance into enthusiasm.
2. **Lower their cost before asking.** Do the pull request, codemod or documentation yourself, and measure the remaining effort on one real repository. "It is easy" persuades nobody; "four files, 90 minutes, here is the diff" does.
3. **Write a one-page ask per team:**

   ```text
   We ask: merge PR 812 and set two environment variables, by 20 May
   Cost to you: about 1 day, measured on the payments service
   You get: cross-service traces for the checkout timeouts in incident 233
   If you do nothing: those timeouts stay undiagnosable; no penalty from us
   Way out: one flag turns it off
   Reply needed: yes with a name, no with a reason, or a date to decide
   ```

4. **Meet likely objectors individually before any group session.** Ask, "What would have to be true for you to support this?" Alter the proposal visibly and credit them.
5. **Get one respected, non-friendly team to go first.** An early win with your allies convinces only allies.
6. **Convert the nod in the room:** "Who will do it, and which sprint is it in?" Silence is the real answer. Record it as a no and work on that.
7. **Publish progress by team fortnightly,** giving credit by name. State facts without shaming; you will need these people again.
8. **Escalate as a priority question,** with the other lead present, once two teams' goals truly conflict.

## Decisions

| Response | Reading | Next move |
|---|---|---|
| "Great idea" with no date | Polite no | Halve the ask |
| Detailed criticism | Engaged | Invite them to co-own that part |
| "No capacity" | Ranking problem | Offer hands, or take it to the shared manager |
| "We tried that" | Knowledge | Get the history before continuing |

## Pitfalls

- **Borrowing the VP's name early.** You get compliance until attention moves on. Keep it for a genuine conflict.
- **Selling your benefit.** "Our platform needs adoption" is your goal, not theirs.
- **Asking for everything.** Six requests get a conversation; one gets done.
- **Doing all the work forever.** Subsidy is for starting. Write down who owns it after the first quarter.
- **Withholding the cost.** Teams that discover hidden work tell others.

## Verify

- Every commitment appears in that team's tracker, assigned by them.
- An engineer on a contributing team can explain the benefit in their own terms.
- Measured effort for the first two adopters is within about 1.5x of the ask; correct the page if not.
- Stop attending for two weeks. If all movement ceases, ownership never transferred.

## References

- [StaffEng: staff archetypes](https://staffeng.com/guides/staff-archetypes/)
- [GitLab: directly responsible individuals](https://handbook.gitlab.com/handbook/people-group/directly-responsible-individuals/)
