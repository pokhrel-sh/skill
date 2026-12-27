---
name: align-teams-with-architecture
description: Compare team boundaries with how code really changes, using co-change and ticket data, then move ownership, interfaces or people in a safe order. Use when most features need several teams, a reorg is proposed, one team owns too many services, or microservices still release in lockstep. Not for cataloguing who owns what; see define-ownership-boundaries.
license: MIT
metadata:
  subcategory: organization
  technologies: any, git
  stage: design
  level: staff
  environment: any
  tools: git
  outputs: coupling report, target team topology, transition plan
  related: define-ownership-boundaries, identify-service-boundaries-with-bounded-contexts, structure-modular-monolith, decide-monolith-versus-microservices, reduce-bus-factor
  version: '1.0'
  provenance: original
---

# Align teams with architecture

End state: most planned work can be completed inside one team, and each remaining cross-team interface is intentional, stable and named.

## Discover

- Take the last 30 finished features. For each, count teams that had to change something, and days spent waiting for another team. Under about 20% needing several teams is workable; above half, the boundary is wrong.
- Measure co-change between top-level areas in a monorepo:

  ```bash
  git log --since="6 months ago" --no-merges --format='@%h' --name-only \
    | awk -F/ '/^@/ {flush(); next} NF>1 {seen[$1"/"$2]=1}
        function flush(  a,b,n) {n=0; for (a in seen) n++;
          if (n>1 && n<9) for (a in seen) for (b in seen) if (a<b) pair[a" + "b]++;
          split("", seen)}
        END {flush(); for (p in pair) print pair[p], p}' | sort -rn | head -20
  ```

  Commits touching nine or more areas are dropped as bulk edits. For separate repositories, join pull requests by ticket ID instead.
- Ask each team to list what it must understand to be on call. A list too long to recall is a load problem, whatever the headcount.

## Workflow

1. **Overlay three maps:** current teams, observed co-change clusters, expected roadmap. Next year's work matters more than last year's.
2. **Label every hot pair:** same team already, wrong ownership, leaky interface, or legitimately collaborative for now.
3. **Try the cheapest remedy first:** move a component's ownership, then fix the interface, then move people, then create a team.
4. **Give each team a type and each pair a mode,** using Team Topologies terms:

   ```text
   Team: Checkout   Type: stream-aligned
   Owns: cart, checkout-api, order events
   Depends on: Platform (X-as-a-Service), Fraud model (complicated-subsystem)
   Interaction with Payments: collaboration until 30 Sept, then X-as-a-Service
   ```

5. **Test survival:** can the team hire, be on call and take leave? Google's guidance for sustainable on-call is a minimum of eight engineers at one site, or six per site across two. Smaller teams need a shared rotation.
6. **Sequence the transition:** agree ownership on paper, transfer knowledge with paired on-call, move alerts and permissions, change the reporting line last.
7. **Freeze further structure changes for two quarters,** so the effect can be observed.

## Decisions

| Finding | Response |
|---|---|
| Services always deploy together, one team | Merge them; the split adds cost only |
| Services always deploy together, two teams | Move both to one team, or redesign the contract |
| Everyone waits for the platform team | Provide self-service; adding tickets staff scales the queue |
| One specialist domain slows all streams | Complicated-subsystem team with a narrow interface |

## Pitfalls

- **Reorganising to fix a technical boundary.** If the schema is shared, new teams inherit the same collision. Split the data access first.
- **Teams named after layers.** Frontend, backend and data groups make every feature a three-party negotiation by design.
- **Permanent collaboration mode.** It is expensive and needs an end date; without one, two teams have become one with two backlogs.
- **Co-change caused by generated files or version bumps.** Inspect ten commits from the top pair before drawing conclusions.
- **Counting teams, not trust.** A re-formed group loses months of working habits. Prefer moving code to moving people.

## Verify

- Replay the next quarter's roadmap against the proposed map: count items needing two or more teams, before and after.
- Each component has one owner, and nobody's on-call duty is spread over more systems than they listed as understood.
- Two quarters later, repeat the 30-feature sample; compare waiting days as well as counts.
- If the hot pair persists after an ownership move, the interface was the cause. Return to step 2.

## References

- [Conway, How do committees invent?](https://www.melconway.com/Home/Committees_Paper.html)
- [Team Topologies key concepts](https://teamtopologies.com/key-concepts)
- [Conway's law](https://martinfowler.com/bliki/ConwaysLaw.html)
- [Google SRE: being on-call](https://sre.google/sre-book/being-on-call/)
