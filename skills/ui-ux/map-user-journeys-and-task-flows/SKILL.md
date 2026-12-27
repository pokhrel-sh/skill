---
name: map-user-journeys-and-task-flows
description: Map how a person gets a job done across channels, then specify each task flow with its states, branches, exits and re-entry points so nothing is discovered during implementation. Use when a feature brief only covers the happy path, when users drop out between email, app and support, when screens exist but nobody can say what happens on back, refresh or timeout. Not for site hierarchy; see design-information-architecture.
license: MIT
metadata:
  subcategory: research
  technologies: any
  stage: discover
  level: mid
  environment: any
  tools: diagramming tool, analytics
  outputs: journey map, task flow diagram, screen-state inventory
  related: design-information-architecture, synthesize-user-interviews, design-onboarding-flows, design-empty-states, turn-vague-requests-into-testable-requirements
  version: '1.0'
  provenance: original
---

# Map user journeys and task flows

End state: one journey map that shows where the experience breaks, and for each important task a flow in which every node lists its states and every edge has a trigger.

## Decisions

- **Journey map** when several channels, people or days are involved, and the question is *where* to invest. One actor, one scenario.
- **Task flow** when the question is *what to build*. It stays inside the product and has a start, a success end and failure ends.
- **Service blueprint** when delays come from staff or systems the user never sees; add rows for those beneath the journey.

Do the journey first if you do not yet know which task matters.

## Workflow

1. **Name the scenario with a trigger and an outcome**: "Received the wrong size; wants the right one before Saturday." A map of "the customer experience" supports no decision.
2. **Lay out phases from evidence**: support tickets, session recordings, funnel events, interviews. Mark each cell as observed or assumed, and use a different colour for assumed.
3. **Record per phase**: action, channel, question in the person's mind, time elapsed, what can go wrong. Waiting is a phase. The three days between request and refund produce more support contacts than the form does.
4. **Draw the task flow** in a text format that can be diffed:

   ```text
   [Email link] -> {token valid?} -no-> [Expired: send new link]
        yes -> {signed in?} -no-> [Sign in, keep destination] -> [Order]
        yes -> [Order] -> {item returnable?} -no-> [Why not + contact]
        yes -> [Reason] -> [Method] -> [Review] -> (submit) -> [Confirmed]
   ```

5. **Walk every node through the state list**: loading, empty, partial, error, no permission, stale, offline, too many, already done. Write "not possible" where that is true, so a blank means unexamined.
6. **Walk every edge through the interruptions**: back, refresh, second tab, double submit, session expiry, deep link in, app killed, returning tomorrow on another device.
7. **Remove steps.** For each question asked, note who uses the answer. WCAG 3.3.7 (Level A) also requires that information already given in the same process is filled in or selectable, rather than typed twice.
8. **Attach an event name to each edge** so that the funnel you ship matches the diagram.

## Pitfalls

- **Averaging actors into one map.** A buyer and an approver have different triggers; the merged line describes nobody.
- **The emotional curve drawn from imagination.** Delete it or tie each dip to a quote or a ticket.
- **Entry assumed at the home screen.** Notifications, search results and shared links land mid-flow without the state earlier steps would have built.
- **A sign-in detour that forgets the destination** and dumps people on the dashboard.
- **Confirmation treated as the end.** People return to ask "did it work?", so the flow needs a status page reachable without the email.
- **Flows with more than about 20 nodes** go unread. Split at a point where the user could sensibly stop.

## Verify

- Give an engineer the flow without explanation. Every question they ask is a missing node or edge.
- Compare real event paths with the diagram; transitions absent from it are bugs or omissions.
- Trigger each failure end in the built product and confirm it offers a next step.
- The screen-state inventory has no blank cells.

## References

- [NN/g: Journey mapping 101](https://www.nngroup.com/articles/journey-mapping-101/)
- [NN/g: User journeys vs. user flows](https://www.nngroup.com/articles/user-journeys-vs-user-flows/)
- [WCAG 2.2: Redundant Entry](https://www.w3.org/WAI/WCAG22/Understanding/redundant-entry.html)
