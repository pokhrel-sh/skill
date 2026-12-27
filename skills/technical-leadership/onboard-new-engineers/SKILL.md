---
name: onboard-new-engineers
description: Prepare an onboarding plan with access ready beforehand, a first production change in week one, graded starter work and exit tests at 30, 60 and 90 days. Use when a new hire starts soon, newcomers wait days for access, setup docs are stale, or people still ask basic questions after three months. Not for reading a codebase yourself; see onboard-to-unfamiliar-codebase.
license: MIT
metadata:
  subcategory: people
  technologies: any
  stage: operate
  level: mid
  environment: any
  tools: none
  outputs: onboarding plan, starter task list, friction log
  related: onboard-to-unfamiliar-codebase, mentor-engineers-deliberately, reduce-bus-factor, write-effective-readme, interview-engineers-fairly
  version: '1.0'
  provenance: original
---

# Onboard new engineers

End state: the newcomer ships a small change to production in the first week, handles a normal ticket alone by day 60, and leaves the setup path better than they found it.

## Discover

- Reconstruct the last joiner's timeline from data: start date, first commit, first production deploy, tenth merged pull request, first on-call shift. The longest gap is what you fix first.
- Ask them which three things they had to learn by asking in chat.
- List each access grant with its approver and its real turnaround. Anything over two working days must be requested before the start date.

## Workflow

1. **Two weeks before:** request laptop, accounts, repository and cloud roles, pager account, calendar invitations. Test one login path using a peer's account profile, since copied roles often miss a group.
2. **The day before:** have an existing engineer follow the setup guide on a clean machine or container, timed. Fix what fails. A guide last run a quarter ago is presumed broken.
3. **Write the plan with exit tests rather than topics:**

   ```text
   Day 1    Local tests pass; has met buddy; knows where to ask
   Week 1   One real change in production, deployed by them
   Day 30   Three merged changes in two components; draws the request path from memory
   Day 60   Takes a normal ticket from triage to release; reviews others' code
   Day 90   Shadowed then led an on-call shift; owns one small area by name
   Buddy: NAME, a third of their time in weeks 1-2, 10% to day 60
   Manager check-ins: weekly to day 30, then fortnightly
   ```

4. **Reserve five starter tasks before arrival.** A good one touches the full path to production, has a visible result, needs no historic argument, and can be late. Grade them: copy change, bug with reproduction, small feature behind a flag.
5. **Pair on the first deployment, including a rollback.** Seeing the undo removes most of the fear.
6. **Explain in this order:** what customers do, how a request flows, how we deploy, how it breaks, and only then the code layout and its history.
7. **Give them a friction log.** Every confusing step gets a line and, where possible, a pull request within the day. After about four weeks they will no longer notice the problems.
8. **Hold the day-30 review both ways:** progress against tests, and what the team failed to provide.

## Decisions

| Newcomer | Adjust |
|---|---|
| First job | Smaller tasks, daily check-in, longer pairing; same week-one deploy |
| Senior hire | Give a real design problem by week three; warn against proposing rewrites in month one |
| Remote or distant time zone | Buddy with four or more shared hours; written questions encouraged in the public channel |
| Several joining together | One session for all, but separate buddies and tasks |

## Pitfalls

- **A reading list as week one.** Without a task to attach it to, little is retained.
- **Starter tasks taken from the bottom of the backlog.** They sat there because they are unclear or nobody wants them. The newcomer then gets stuck in a decision that was never made.
- **Buddy with a full sprint.** Interruptions feel like imposing. Reduce their planned work explicitly.
- **"Ask me anything."** Newcomers underreport being stuck. Set a rule: after 30 minutes, post what you tried.
- **On-call as the introduction.** Paging someone who cannot read the dashboards teaches dread.

## Verify

- Time from start to first production change, and to the tenth merged pull request, is recorded and compared with the previous two joiners.
- At day 30, they explain one production request aloud and a teammate notes errors.
- The setup guide has at least one commit from every recent joiner.
- Standing access left over from temporary grants is removed by day 90.

## References

- [Google SRE: accelerating SREs to on-call](https://sre.google/sre-book/accelerating-sre-on-call/)
- [Software Engineering at Google: knowledge sharing](https://abseil.io/resources/swe-book/html/ch03.html)
