---
name: build-assessment-and-grading-systems
description: Build online quizzes, exams and grading that save every answer, enforce time limits on the server, version questions and support fair regrading. Use when students lose answers at the deadline, editing a question changes past results, answers leak in the page source, accommodations are handled by hand, or everyone submits in the same minute. Not for sending grades to an LMS; see integrate-learning-tools-with-lti.
license: MIT
metadata:
  subcategory: education-research
  technologies: any
  stage: design
  level: mid
  environment: education technology
  tools: load generator, screen reader
  outputs: attempt model, autosave protocol, scoring pipeline, regrade procedure
  related: integrate-learning-tools-with-lti, protect-student-data, handle-time-zones-and-calendars-correctly, implement-idempotency-keys, plan-scaling-from-hundreds-to-millions
  version: '1.0'
  provenance: original
---

# Build assessment and grading systems

End state: each attempt is a self-contained record of what was shown, answered and scored, by which rules, so any grade can be explained or recomputed.

## Workflow

1. **Version questions immutably.** Editing creates a new version; an attempt pins the version ID, the option order and the random seed used. Showing a past attempt with the present question text is the commonest appeal.
2. **Compute the deadline on the server at start:** `min(start + duration * accommodation, window_close + extension)`. Send the remaining seconds to the client for display only. Laptop clocks are wrong, and students change them.
3. **Autosave per question** after a short pause in typing and on navigation, with a client sequence number. The server keeps the highest. Show "saved at 10:42" so that failures are noticed.
4. **Queue answers on the device** when offline and upload on reconnection, with recorded client times. Decide the policy for late uploads in advance.
5. **Submit is a state change, not a data upload.** All answers are already saved. At the deadline a server job closes open attempts and grades what exists.
6. **Score in a pipeline:** automatic items at once, manual items to a queue, then release by policy. Store points per item together with rubric version, grader and time.
7. **Regrade as a new scoring run** over stored answers, show the difference per student, then publish. Decide whether scores may go down after a correction before anyone sees the outcome.

## Decisions

- **Correcting a flawed question during an exam:** do not alter it live. Announce, then after the exam accept several answers or drop the item for everyone.
- **Partial credit:** define rounding and negative marking once, at the total rather than for each item.
- **Interoperability:** import and export with QTI 3.0 if schools own the item bank. Check a sample first, since vendors support different subsets.
- **Machine-scored writing:** use as a first or second reader with human review of disagreements, and tell students. Keep the prompt, model version and output for appeals.

## Pitfalls

- **Answer keys in the payload.** Correct flags, explanations, sequential IDs or image names such as `correct.png` arrive in the browser. Inspect the network tab with a student account.
- Start and finish are synchronised: the whole class loads at 09:00 and submits at 10:00. Size for that minute, and spread automatic closing over a few seconds.
- An accommodation set after the attempt starts must recompute the deadline of the running attempt.
- "Due 11:59 pm" needs the course's time zone, not that of the server or a travelling student.
- Two tabs overwrite each other with stale answers unless the sequence belongs to the attempt.
- Focus-loss and proctoring signals produce false accusations, notably for assistive technology users. Treat them as notes for a human.
- A countdown must be operable with a screen reader and extendable, as WCAG 2.2 criterion 2.2.1 addresses with exceptions for essential limits. Ask your accessibility office.

## Verify

- Kill the network 30 seconds before the deadline; saved answers are graded, and the record states what was late.
- Edit a question after ten attempts; old attempts display and total exactly as before.
- Load test with the entire cohort starting within 60 seconds and closing within 10.
- Regrade twice with the same rules and obtain an empty difference.
- Complete an exam with keyboard and screen reader only.

## References

- [QTI 3.0 implementation guide](https://www.imsglobal.org/spec/qti/v3p0/impl)
- [WCAG 2.2](https://www.w3.org/TR/WCAG22/)
