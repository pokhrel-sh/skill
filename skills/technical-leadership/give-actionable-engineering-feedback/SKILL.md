---
name: give-actionable-engineering-feedback
description: Prepare feedback to an engineer as observed situation, behaviour, consequence and one request, with wording to use and a follow-up check. Use when a colleague's reviews are harsh, estimates keep slipping silently, someone dominates design meetings, or feedback you gave produced no change. Not for comments on a diff; see review-code-for-correctness-risks.
license: MIT
metadata:
  subcategory: people
  technologies: any
  stage: operate
  level: mid
  environment: any
  tools: none
  outputs: feedback script, follow-up note
  related: mentor-engineers-deliberately, review-code-for-correctness-risks, lead-without-authority, write-blameless-postmortems
  version: '1.0'
  provenance: original
---

# Give actionable engineering feedback

End state: the person can repeat back what happened, why it mattered and what to do next time, and you both know when you will look at it again.

## Discover

- Find two or three dated examples and reread the source. Memory sharpens tone. If you cannot produce one, you have a feeling to investigate, not feedback to give.
- Rule out the system. An engineer who ships without tests on a suite that takes 70 minutes may need a faster suite.
- Decide the category and say it at the start: a small adjustment, a repeated pattern, or a performance concern. The third belongs to their manager and HR process, not to a peer.

## Workflow

1. **Draft it in four lines:**

   ```text
   Situation:   Tuesday, review of the retry change
   Behaviour:   You wrote "did you even run this?" and requested changes without naming the bug
   Consequence: Priya closed the PR and asked me whether to stay on this service
   Request:     Name the failing case, and move to a call after two rounds
   ```

2. **Apply the camera test to the behaviour line.** A recording must be able to show it. "Careless", "not senior enough" and "negative attitude" fail.
3. **Make the consequence concrete:** hours, an incident, a person's reaction, a delayed release. If you cannot find one, consider not raising it.
4. **Choose one request.** Three improvements in one talk produce none.
5. **Ask before explaining motives.** "Here is what I saw. What was going on?" Then wait. You may learn that a constraint, or your own unclear instruction, caused it.
6. **Deliver within a couple of days, privately, by voice.** Text strips tone, and a scheduled "can we talk?" with no subject creates a night of dread. State the subject in the invitation.
7. **Agree the check:** "Let's look at your reviews from the next two weeks on the 14th."
8. **Send a two-line summary** for patterns, so that neither side reconstructs it later.

## Decisions

| Vague | Say instead |
|---|---|
| "Communicate more" | "When a date moves, post the new date in the channel that day" |
| "Be more proactive" | "Raise a blocker after half a day, with who you need" |
| "Great work!" | "Your rollback note let support answer 40 tickets without us. Do that for every launch" |
| "Your designs are over-engineered" | "The plugin layer has one plugin and cost a week. Add the second case when it exists" |

For one mild instance, mention it lightly or let it go. At the third, name the pattern rather than the latest event. For harassment, discrimination or safety concerns, skip this procedure and use the formal channel straight away.

## Pitfalls

- **The praise sandwich.** People keep the bread. Give praise separately, and make it just as specific.
- **"People are saying..."** Anonymous crowds cannot be answered. Speak from what you observed, or help the affected person raise it.
- **Softening until the message vanishes.** If you leave relieved and they leave cheerful, check what they heard.
- **Saving it for review season.** A surprise in a written review means that feedback was withheld for months.
- **Uneven standards.** Would you say the same to someone of another gender, accent or seniority? Compare your last five pieces of feedback.

## Verify

- Ask, "What are you taking from this?" Their version includes the behaviour and the request.
- On the agreed date, inspect the actual artefacts, then report what changed, including improvement.
- If two rounds yield no change, reconsider your diagnosis or involve the manager, with the notes.
- Ask how it landed, and record one thing to alter in your delivery.

## References

- [CCL: Situation-Behavior-Impact and intent](https://www.ccl.org/articles/leading-effectively-articles/closing-the-gap-between-intent-vs-impact-sbii/)
- [Google engineering practices: writing review comments](https://google.github.io/eng-practices/review/reviewer/comments.html)
