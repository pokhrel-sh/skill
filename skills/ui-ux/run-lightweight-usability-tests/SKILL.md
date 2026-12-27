---
name: run-lightweight-usability-tests
description: Plan and run a small moderated or unmoderated usability test, five to eight people per audience, and turn what they did into ranked fixes with honest confidence. Use when a flow is about to ship untested, when the team argues about which design is clearer, or when someone wants to claim "80% of users succeeded" from five sessions. Not for open-ended discovery interviews; see synthesize-user-interviews.
license: MIT
metadata:
  subcategory: research
  technologies: any
  stage: test
  level: mid
  environment: any
  tools: screen recording, spreadsheet
  outputs: task script, observation grid, ranked findings
  related: synthesize-user-interviews, map-user-journeys-and-task-flows, audit-interfaces-from-screenshots, analyze-ab-tests
  version: '1.0'
  provenance: original
---

# Run lightweight usability tests

End state: a list of observed problems, each with who hit it, on which step, a recording timestamp and a severity, plus fixes that were retested.

## Workflow

1. **Write the decision first**: "If two or more people fail to find delivery options, we move them before payment." A test with no decision attached produces a slide deck.
2. **Choose three to five tasks** drawn from real goals. Give a situation and an end condition, and strip out words that appear in the interface. "Find a present under $40 that arrives by Friday" is a test; "Use the delivery filter" is a reading exercise.
3. **Pilot with one person** outside the team. Discard that session. It exists to catch broken test data, dead prototype links and tasks that run twice as long as planned.
4. **Recruit by behaviour, not demographics**: "booked travel online in the last three months". Screen with questions whose right answer is not obvious.
5. **Run 45-60 minutes each**, in the environment they normally use, including their own phone, zoom level and assistive technology.
6. **Stay quiet.** When asked "do I click here?", answer "what would you expect?" Count to ten before helping, and score any help as a failed task.
7. **After every task ask one question**, the Single Ease Question ("Overall, how difficult or easy was this task?" on a 7-point scale), then why.
8. **Log in a grid**, tasks by participants, one row per observed behaviour. Review it after session three: fix blockers immediately and test the fix on the remaining people.
9. **Rank** by severity times number affected, where severity is blocked, wrong result without noticing, delayed, or annoyed.

## Decisions

- **Five people per distinct audience** finds problems that affect many users. The usual "85% of problems" figure assumes each problem hits 31% of users. For a problem that hits 10%, five sessions find it only 41% of the time: `1 - (1 - p)^n`.
- **Twenty or more** if you need a success rate or a comparison to report as a number.
- **Unmoderated** when tasks are short with a detectable end state. **Moderated** when the reason matters or the prototype is fragile.
- **Three rounds of five** beat one round of fifteen, because later rounds test the fixes.

## Pitfalls

- **Five out of five succeeding is weak evidence.** The one-sided 95% lower bound on the true success rate is about 55%. Report "5 of 5", never "100%".
- **Silent failure looks like success.** People finish confidently with the wrong plan selected. Check the resulting data, not the final screen.
- **Asking "would you use this?"** yields politeness. Ask when they last did this and what they used.
- **Think-aloud slows people down**, so time-on-task from those sessions is not comparable with analytics.
- **Colleagues and power customers** know the vocabulary, which hides labelling problems completely.
- **Recordings hold personal data.** Get consent for the specific use, set a deletion date, and use test accounts and cards.

## Verify

- Every finding links to at least one timestamp; anything phrased "users want" without one is deleted.
- Someone who did not moderate scores two recordings on the same grid, and the success calls agree.
- The top three problems were retested on new people and no longer block anyone.

## References

- [NN/g: Why you only need to test with 5 users](https://www.nngroup.com/articles/why-you-only-need-to-test-with-5-users/)
- [NN/g: How many test users in a usability study?](https://www.nngroup.com/articles/how-many-test-users/)
- [NN/g: Task scenarios for usability testing](https://www.nngroup.com/articles/task-scenarios-usability-testing/)
