---
name: choose-test-portfolio-by-risk
description: Decide which kinds of tests a system needs, and how many, from its actual failure modes and past escaped defects rather than a pyramid diagram. Use when a team asks what to test first, argues unit versus end-to-end, has high coverage but keeps shipping bugs, or has an E2E suite nobody trusts. Not for merge or release thresholds; see define-release-validation-gates.
license: MIT
metadata:
  subcategory: strategy
  technologies: any
  stage: design
  level: senior
  environment: any
  tools: issue tracker, git, ci history
  outputs: failure-mode table with assigned test level, list of tests to add and delete, escape-rate baseline
  related: define-release-validation-gates, design-testable-architecture, interpret-coverage-usefully, write-consumer-driven-contract-tests, speed-up-slow-test-suites
  version: '1.0'
  provenance: original
---

# Choose a test portfolio by risk

End state: every important failure mode has one named test level that owns it, duplicated coverage is deleted, and the choice can be checked against defects that escaped.

## Discover

- Take the last 20-30 production defects. For each, write the **lowest level at which it could have existed as a failing test**. This one column usually settles the unit-versus-E2E argument.
- Export per-level run time, failure count and rerun-to-green count from CI.
- List dependencies the team mocks. Every mock is an unverified claim that needs an owner somewhere else.

## Workflow

1. **Write failure modes, not features**: "refund issued twice after a retry", not "refunds". Score impact and likelihood in three bands; finer scales create false precision.
2. **Assign the level by where the defect lives.**

   | Defect lives in | Level that can see it | Level that stays green regardless |
   |---|---|---|
   | Branching, arithmetic, state transitions | Unit or property test | E2E, which samples one path |
   | SQL, ORM mapping, constraints, isolation | Real engine in a container | Unit with a mocked repository |
   | Field names, status codes between services | Contract test | Each side's own mocked suite |
   | Wiring, config, auth middleware, migrations | One in-process boot test plus a deployed smoke test | Everything above |
   | Layout, focus, browser events | Browser test | jsdom, which performs no layout |
   | Load, timeouts, resource exhaustion | Load or fault test | All functional levels |

3. **Assign one owner level per failure mode.** A second level is justified only when it can fail for a different reason.
4. **Budget the unstable levels with arithmetic.** The chance that a clean change goes red is `1 - (1 - f)^n`. Fifty E2E tests at a 0.5% flake rate fail 22% of good builds; 1,000 tests at 0.1% fail 63%. Fix `n` from the red rate the team will tolerate, typically under 2%.
5. **Reserve E2E for journeys whose loss stops revenue or access**: sign-in, checkout, the core write path. Push input variations down.
6. **Delete.** A test that never failed in a year and duplicates a lower-level one costs time on each run. Before removal, break the code it claims to protect and confirm that something else goes red.
7. **Record what you decided not to test**, with the detection that replaces it, such as an alert or a canary.

## Decisions

- Thin glue over a database: more integration tests than unit tests. The pyramid assumes logic lives in units, and here there is little.
- Pricing, parsing, scheduling: unit and property tests dominate.
- Many services owned by different teams: contracts replace the shared staging suite, which otherwise tests whichever versions happen to be deployed.
- Prototype with weeks to live: one smoke test per journey, nothing below it.

## Pitfalls

- **Counting tests per level as the goal.** Ratios follow architecture; copying another company's ratio copies its architecture assumptions.
- **Escapes labelled "missing E2E"** because the user saw the bug in the UI. Where it was seen is not where it lived.
- **Manual regression scripts omitted from the table.** They are part of the portfolio and usually its costliest row.

## Verify

- Replay five past defects as deliberate bugs. The assigned level catches each, and you can name the test.
- Track escaped defects by the assigned level for a quarter. A level with repeated escapes gets investment; one with none and high cost gets trimmed.
- The red rate on known-good commits stays below the figure from step 4.

## References

- [Software Engineering at Google: Testing Overview](https://abseil.io/resources/swe-book/html/ch11.html)
- [The Practical Test Pyramid](https://martinfowler.com/articles/practical-test-pyramid.html)
