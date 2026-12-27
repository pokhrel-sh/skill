---
name: mentor-engineers-deliberately
description: Turn mentoring into a written growth plan with evidence of the gap, a stretch assignment, a support level that fades and a date to check transfer. Use when mentoring chats feel pleasant but nothing changes, a mentee asks how to reach senior, or a senior keeps answering the same questions. Not for one corrective conversation; see give-actionable-engineering-feedback.
license: MIT
metadata:
  subcategory: people
  technologies: any
  stage: operate
  level: senior
  environment: any
  tools: none
  outputs: growth plan, delegation record
  related: give-actionable-engineering-feedback, onboard-new-engineers, review-code-for-correctness-risks, reduce-bus-factor
  version: '1.0'
  provenance: original
---

# Mentor engineers deliberately

End state: within about a quarter, the mentee does one specific thing without you that they could not do before, and an artefact proves it.

## Discover

- Ask, "What do you want to be trusted with in six months?" and "What did you avoid last month?" The second answer is often the gap.
- Collect evidence, not impressions: their last ten pull requests, one design doc, one incident or ambiguous ticket. Tag review comments by kind (correctness, scope, testing, naming, communication). A kind that repeats three times or more is a pattern.
- Clarify your role. A mentor advises, a manager evaluates, a sponsor spends reputation to get someone an opportunity. If the obstacle is opportunity, advice will not help.

## Workflow

1. **Choose one skill for 6-12 weeks,** phrased as observable behaviour:

   ```text
   Skill: scope an ambiguous request into a sequenced plan
   Evidence of gap: tickets A and B grew 3x; questions surfaced in week 3
   Assignment: owns the export redesign, from request to rollout
   Support now: L2      Target: L4
   I will: review the plan within 1 day. I will not: rewrite it
   Checkpoints: plan 12 May, midpoint 2 June, retro 30 June
   Proof: a second project scoped alone, estimate within 30%
   ```

2. **Pick real work one notch too hard,** where failure costs days, not customers. Exercises do not transfer, and critical-path work makes you take over.
3. **State the support level aloud for each task:**

   ```text
   L1 watch me, I narrate      L2 you propose, I decide
   L3 you decide, tell me first      L4 you decide, tell me after
   ```

4. **Expose reasoning, not answers.** When asked "should I use a queue?", ask what they would do and what would change their mind. After about 15 minutes of real stuckness, give a direct hint; withholding forever is not teaching.
5. **Alternate sessions:** one on their live work, one reviewing a decision of yours that went badly.
6. **Fade after two unaided successes** at a level. Move up on the third task even if you would have done it differently.
7. **Close the loop:** compare the proof with the evidence of the gap, then choose the next skill or end the arrangement.

## Decisions

| Observation | Adjustment |
|---|---|
| Knows what to do, hesitates | Raise the level; ask for a decision by a set time |
| Confident, repeatedly wrong | Drop one level; have them predict the outcome before acting |
| Same comment on every review | Create a checklist together, and have them self-review against it |
| Growing, but nobody notices | Sponsor: get them the presentation or the lead role, by name |

## Pitfalls

- **Rescuing.** You fix the pull request at 6 pm and they learn that you will. Ask for the next smallest step instead.
- **Cloning yourself.** Style preferences get coached as if they were defects. Before commenting, name the failure their approach causes.
- **Mentee-free agendas.** If you bring the topics for three sessions in a row, the goal is yours.
- **Confidences leaking into evaluation.** Agree at the start what you will and will not tell their manager.
- **Only mentoring people who ask.** Requests skew towards the already confident; check who on the team has nobody.

## Verify

- The mentee can state the current skill, support level and proof without looking them up.
- The targeted comment category falls across their next ten reviews.
- They complete a comparable task while you are on leave.
- Ask, "What did I do that got in your way?" at the retro, and change one item.

## References

- [Software Engineering at Google: knowledge sharing](https://abseil.io/resources/swe-book/html/ch03.html)
- [StaffEng: staff archetypes](https://staffeng.com/guides/staff-archetypes/)
