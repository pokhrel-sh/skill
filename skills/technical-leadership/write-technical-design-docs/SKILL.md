---
name: write-technical-design-docs
description: Produce a design doc that gets a real decision, with load arithmetic, non-goals, rejected alternatives and an explicit list of what reviewers must decide. Use when a change spans several components, is expensive to reverse, or a draft keeps collecting nitpicks without approval. Not for recording a decision already made (write-architecture-decision-records) or running the approval process (run-rfc-process).
license: MIT
metadata:
  subcategory: writing
  technologies: any
  stage: design
  level: mid
  environment: any
  tools: none
  outputs: design document, decision request list
  related: run-rfc-process, write-architecture-decision-records, compare-technical-approaches-with-decision-matrix, conduct-architecture-review, estimate-work-with-ranges-and-risk
  version: '1.0'
  provenance: original
---

# Write a technical design doc

End state: a named approver has said yes, no, or yes with listed changes to specific questions, and an engineer who missed the meetings could explain why the losing options lost.

## Discover

- Decide whether the doc is warranted. If you cannot name a trade-off, you are writing an implementation manual: open the pull request instead. Write one when undoing the choice would cost weeks, when it creates persistent data or a public contract, or when another team must change something.
- Collect measured inputs first: current peak request rate, row counts and growth, p99 of each dependency, monthly cost. A design argued from adjectives cannot be reviewed.
- Ask the approver: "What would make you reject this?" Their answer becomes a section.

## Workflow

1. **Write the decision block first** and circulate it alone for a day. A wrong question is cheap to fix at this stage.

   ```text
   Status: draft | in review | approved | superseded by LINK
   Approver: one person          Decide by: DATE
   Decisions needed:
     D1. Store preferences per user or per device? (recommend: per user)
     D2. Accept up to 60 s of duplicate sends during failover? (recommend: yes)
   Not up for discussion: message broker choice, settled in ADR-14
   ```

2. **State goals as checkable numbers and non-goals as tempting things you refuse.** "Will not crash" is no non-goal. "No per-message scheduling, although sales asked for it" is.
3. **Show the arithmetic.** For example, 2M users x 5 messages = 10M/day, about 116/s average; at 8x peak, roughly 930/s. Show the factor you guessed, since reviewers can correct a guess only if they can see it.
4. **Draw the context diagram, then walk one write and one failure through it.** Include schemas only where they carry a trade-off.
5. **Give each alternative the condition under which it would win.** "Choose polling if volume stays below 50/s." An alternative with no such condition is a straw man.
6. **Cover the operating life:** migration and rollback, who is paged, what is deleted and when, access to personal data, monthly cost at launch and at 10x.
7. **Review in two passes:** two likely objectors first, then the wider list. Close each thread by editing the doc, not by replying in the margin.
8. **Freeze on approval.** Record later changes as dated amendments or decision records.

## Decisions

| Situation | Form |
|---|---|
| One team, a few weeks, one contested choice | 1-3 page mini doc |
| Several teams or a new persistent store | Full doc, around 10-20 pages at most |
| Unknown feasibility | Spike first, then a doc containing the results |

## Pitfalls

- **Comments cluster on naming and API shape** because the real decision is buried on page nine. Move it to the block at the top.
- **Prototype code already merged.** Reviewers sense the outcome is fixed and stop objecting. Label the prototype disposable or admit the decision is made.
- **"We will monitor it"** without a metric, threshold and recipient hides an unsolved failure mode.
- **Approval by many.** Six approvers means nobody rejects it. Name one, and list the rest as consulted.

## Verify

- Have an engineer outside the project read for 15 minutes, then state the decision, the main risk and why the runner-up lost. Rewrite whichever they miss.
- Recompute every number from its stated inputs.
- Each entry in the decision block has an answer, a name and a date.
- After launch, compare actual load and cost with the doc, and append the difference.

## References

- [Design docs at Google](https://www.industrialempathy.com/posts/design-docs-at-google/)
- [Kubernetes enhancement proposal template](https://github.com/kubernetes/enhancements/blob/master/keps/NNNN-kep-template/README.md)
