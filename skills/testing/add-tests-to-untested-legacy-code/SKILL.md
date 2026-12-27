---
name: add-tests-to-untested-legacy-code
description: Get the first useful automated tests into a codebase that has none, choosing where to begin, breaking just enough dependencies, and ratcheting on changed lines. Use when a repo has zero or near-zero tests, a class cannot be constructed in a test, or a manager asks for "80% coverage" on old code. Not for recording existing behaviour before one risky edit; see characterize-legacy-code-before-change.
license: MIT
metadata:
  subcategory: strategy
  technologies: any, java, python
  stage: maintain
  level: mid
  environment: any
  tools: git, diff-cover, coverage tool
  outputs: hotspot list, runnable test harness, first seams, changed-line coverage gate
  related: characterize-legacy-code-before-change, design-testable-architecture, interpret-coverage-usefully, choose-mocks-fakes-and-stubs, run-integration-tests-with-testcontainers
  version: '1.0'
  provenance: original
---

# Add tests to untested legacy code

End state: a test command that runs in CI, tests around the code that changes most, and a rule that prevents new untested lines without demanding a rewrite.

## Discover

Rank files by how often they change, then read the top ten for complexity. Code that is ugly but never edited does not need tests.

```bash
git log --since="12 months ago" --format= --name-only -- src | sort | uniq -c | sort -rn | head -20
git log --since="12 months ago" --format= --name-only -i -E --grep="fix|bug|hotfix" -- src | sort | uniq -c | sort -rn | head -20
```

A file near the top of both lists is the starting point.

## Workflow

1. **Make one trivial test run in CI first.** On old builds the test runner, classpath and database setup are most of the work. Prove them with `assert true`, then delete it.
2. **Add an outside-in smoke layer**: boot the application against a container database and hit five main endpoints or jobs. These tests need no refactoring and protect the restructuring that follows.
3. **Try to construct the target class in a test.** Let the errors list the dependencies instead of reading the whole class.
4. **Break one dependency with the smallest seam that works.**

   | Obstacle | Seam |
   |---|---|
   | `new Gateway()` inside a method | Extract `protected Gateway gateway()`, override in the test |
   | Constructor connects | Second constructor taking the dependency; the old one delegates to it |
   | Static or singleton call | Wrap in an instance method. `Mockito.mockStatic` is a stopgap, active only on the thread that opened it |
   | Global read at import (Python) | `patch` the name in the module that *uses* it, not where it is defined |
   | 600-line method | Sprout: put the new logic in a tested function and call it |

5. **Write the test for the change you must make today.** Bug fix: reproduce it red, then fix. Feature: test the sprouted function.
6. **Ratchet on changed lines, not the total.** Fetch the base branch, then:

   ```bash
   git fetch origin main
   diff-cover coverage.xml --compare-branch=origin/main --fail-under=80
   ```

   It reports "No lines with coverage information in this diff" when paths in the XML do not match git paths, and that passes. Run coverage from the repository root.
7. **Pin known-wrong behaviour** as a strict expected failure (`xfail(strict=True)`, `it.fails`), so that whoever fixes it is told to update the test.

## Pitfalls

- **A coverage target on the whole repository** yields getter tests and assertion-free calls on the easiest files, and leaves the hotspots untouched.
- **Refactoring to testability before any test exists.** Restrict pre-test edits to IDE-automated extract and parameterise steps, one per commit.
- **Mocking everything to get inside.** The result repeats the implementation line by line and blocks the refactor it was meant to allow.
- **Overriding a method called from the constructor.** The subclass field used by the override is still null in Java and C#.
- **A shared developer database as the fixture.** Tests pass until someone edits a row. Use a disposable instance from day one.

## Verify

- The suite passes from a fresh clone on another machine, twice, in a different order.
- Revert the most recent fix. Its test goes red with a message that names the behaviour.
- After a month, at least half of the top-ten hotspot files have a test that failed for a genuine reason during development. If none ever failed, they are not where the risk is.

## References

- [Legacy seams](https://martinfowler.com/bliki/LegacySeam.html)
- [diff-cover](https://github.com/Bachmann1234/diff_cover)
