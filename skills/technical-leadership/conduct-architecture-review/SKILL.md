---
name: conduct-architecture-review
description: Run an architecture review that scores measurable scenarios, walks failures through the design and ends in owned findings rather than opinions. Use when a design needs scrutiny before build, a review board has become a rubber stamp or a bottleneck, or an existing system must be assessed before a scale-up. Not for code diffs; see review-code-for-correctness-risks.
license: MIT
metadata:
  subcategory: decisions
  technologies: any
  stage: design
  level: staff
  environment: any
  tools: none
  outputs: utility tree, findings register, review verdict
  related: write-technical-design-docs, compare-technical-approaches-with-decision-matrix, threat-model-with-stride, document-architecture-with-c4, run-rfc-process
  version: '1.0'
  provenance: original
---

# Conduct an architecture review

End state: a ranked list of findings, each tied to a scenario the business cares about, with an owner and a disposition. The design still belongs to its authors.

## Discover

- Schedule when options remain open, roughly after the main choices and before a quarter of the build. At 90% complete, a review can only produce regret.
- Get the document, one diagram with every datastore and external call, and current load figures three days ahead. No material means no meeting.
- Ask the sponsor for the two outcomes that would make this system a failure. They weight everything else.

## Workflow

1. **Build a small utility tree, as in ATAM.** Write scenarios with stimulus, environment and measurable response. Rate business importance and technical difficulty.

   ```text
   Availability
     S1 Primary zone lost at peak -> checkout resumes in 60 s, no lost orders   (H,H)
   Modifiability
     S2 Add a payment provider -> one team, under 10 days                       (H,M)
   Cost
     S3 Traffic doubles -> monthly cost rises under 1.6x                        (M,M)
   ```

2. **Spend the session on the (H,H) scenarios.** In 90 minutes: 10 context, 60 on three or four scenarios, 20 on findings.
3. **Walk each scenario arrow by arrow.** At every hop ask: what if this is slow rather than down? Who retries, how many times, and does the total exceed the caller's timeout? Which copy is right after a partial write?
4. **Check the omissions diagrams usually have:** batch jobs, admin tools, the backfill, credential rotation, the deploy pipeline, and how the first empty environment is created.
5. **Classify what you hear:**
   - *Risk*: a choice that may fail a scenario.
   - *Sensitivity point*: one parameter that swings a result, such as cache hit rate.
   - *Trade-off point*: a parameter that helps one quality and harms another.
   - *Non-risk*: a sound choice and the assumption supporting it. Record these, because they expire when the assumption does.
6. **Write findings the same day:**

   ```text
   F2 (blocks build) S1 fails: the queue is single-zone, so orders accepted in the last ~30 s vanish.
   Evidence: design section 4; broker setting
   Needed: zone-replicated queue, or sponsor accepts the loss in writing
   Owner: NAME   Due: DATE   Disposition: fix | accept | investigate
   ```

7. **Give one of three verdicts:** proceed, proceed with listed conditions, or return with specific questions. Set a date to close conditions.

## Decisions

| Change | Review depth |
|---|---|
| Reversible within days, one team | Peer comment on the document |
| New datastore, public contract or shared platform | Full session |
| Regulated or safety-relevant data | Full session plus the relevant specialist |

## Pitfalls

- **"I would have used X."** Convert it into a scenario the present design fails, or drop it.
- **Reviewers redesigning live.** You end up with an unowned design. Ask questions; authors bring back answers.
- **Everything rated high.** Permit at most three (H,H) entries.
- **A standing board with a queue of weeks.** Teams route around it. Track days from request to verdict; delegate low-risk reviews when the median exceeds five.

## Verify

- Every finding cites a scenario and evidence; those with neither are removed.
- The authors agree the findings are accurate, even where they disagree on severity.
- "Accept" items carry the name of someone with authority over that loss.
- Three to six months after launch, compare incidents with the list. An unlisted cause becomes a prompt for the next review.

## References

- [SEI: Architecture Tradeoff Analysis Method](https://www.sei.cmu.edu/library/architecture-tradeoff-analysis-method-collection/)
- [AWS Well-Architected Tool user guide](https://docs.aws.amazon.com/wellarchitected/latest/userguide/intro.html)
- [Google SRE: non-abstract large system design](https://sre.google/workbook/non-abstract-design/)
