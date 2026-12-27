---
name: interview-engineers-fairly
description: Build a structured interview kit with a job-derived competency matrix, fixed questions, anchored rubrics, independent scoring and stage pass-through checks. Use when interviewers disagree wildly, debriefs turn on "culture fit" or the loudest voice, everyone asks the same algorithm puzzle, or one stage may be filtering a group unfairly. Includes the US four-fifths check.
license: MIT
metadata:
  subcategory: people
  technologies: any
  stage: design
  level: senior
  environment: any
  tools: spreadsheet
  outputs: competency matrix, question kit with rubrics, stage pass-through report
  related: give-actionable-engineering-feedback, onboard-new-engineers, use-engineering-metrics-responsibly
  version: '1.0'
  provenance: original
---

# Interview engineers fairly

End state: two interviewers who see the same answer give the same score, each competency is tested on purpose, and the hiring decision can be explained from written evidence.

## Discover

- Write down what the last three successful hires in this role actually did in their first six months. Those tasks, not the job advert, define the competencies.
- Pull the last 20-30 loops: score per interviewer, stage reached, outcome. Someone who gives nearly everyone the same score supplies no information.
- Find duplicates and holes: which skill is tested three times, and which never?

## Workflow

1. **Limit the matrix to four to six competencies,** each with one primary and one backup session.

   ```text
   Competency               Phone  Coding  Design  Debugging  Past work
   Working code, own tests    b      P
   Diagnoses unknown failure                          P          b
   Reasons about trade-offs                  P                   b
   Resolves disagreement                                         P
   ```

2. **Fix the questions and their order per role.** Allow scripted follow-ups only. Free-form probing gives some candidates more help than others.
3. **Anchor every score with behaviour** before the first candidate sees the question:

   ```text
   Question: this service returns 502s for 1% of requests. Here are the logs.
   1  Proposes fixes before looking at evidence
   2  Reads logs, follows one theory, needs prompting to test it
   3  States two hypotheses and picks a check that separates them
   4  As 3, and explains how to confirm the fix and prevent recurrence
   Hints allowed: A (no score change), B (maximum 3)
   ```

4. **Pilot on two colleagues who do the job.** If a strong engineer scores 2, the question is wrong. If it needs the full hour from them, it is too long.
5. **Tell candidates the format beforehand,** including whether AI assistants are allowed, and offer accommodations to everyone in the invitation rather than waiting to be asked.
6. **Submit scores and verbatim notes before seeing anyone else's.** Lock them in the tracking tool; early visibility drags later scores.
7. **Debrief by competency, not by person.** Start with the widest score gap and read the evidence aloud. The most senior person speaks last.
8. **Decide against the bar set in advance.** Do not rank a candidate against whoever was interviewed that morning.

## Decisions

| Situation | Action |
|---|---|
| Scores differ by 2 or more on one competency | Compare notes with the anchors; run a targeted extra session only if evidence is missing |
| "Not a culture fit" | Require the behaviour and the competency, otherwise strike it |
| Take-home exercise | Cap at about two hours, score blind, and offer a live equivalent |
| Referred candidate | Same loop; the referrer does not interview |

## Check for adverse impact

In the US, 29 CFR 1607.4(D) treats a group's selection rate below four-fifths of the highest group's rate as general evidence of adverse impact. Example: 30 of 60 pass against 12 of 40, so 50% against 30%, a ratio of 0.6. The rule is a flag, not a verdict: small samples can produce a low ratio by chance, and a smaller gap may still count if it is significant. Compute by stage as well as overall. Handle demographic data through HR and employment counsel, because rules on collecting it vary by country.

## Pitfalls

- **Rubric written after the interviews.** It codifies the first impression.
- **Trivia as a proxy for seniority.** Knowing a flag measures recent exposure.
- **Shadowing without calibration.** A new interviewer should score two or three sessions silently and compare before their vote counts.
- **"Strong hire" with one line of notes.** It cannot be examined later. Return it.

## Verify

- Have two people score the same recorded or mock answer; aim for agreement within one point on nearly all competencies.
- Every rejection cites a competency, an anchor and a quotation.
- Review pass-through by stage every quarter, and change the outlier stage first.
- Six months after a hire, compare scores with observed work, remembering that rejected candidates are invisible to this check.

## References

- [OPM: structured interviews](https://www.opm.gov/policy-data-oversight/assessment-and-selection/structured-interviews/)
- [EEOC: Uniform Guidelines questions and answers](https://www.eeoc.gov/laws/guidance/questions-and-answers-clarify-and-provide-common-interpretation-uniform-guidelines)
