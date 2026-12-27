---
name: run-mutation-testing
description: Run mutation testing with Stryker, PIT or mutmut on a narrow scope, read surviving mutants correctly and turn them into better assertions without wrecking CI time. Use when coverage is high but tests catch little, you must judge whether a suite would notice a bug, mutation runs take hours, or the mutation job always passes. Not for finding unexecuted code; see interpret-coverage-usefully.
license: MIT
metadata:
  subcategory: advanced
  technologies: stryker, pitest, mutmut, java, javascript, python
  stage: test
  level: mid
  environment: ci
  tools: stryker, pitest, mutmut
  outputs: scoped mutation config, triaged survivors, added assertions, incremental ci job
  related: interpret-coverage-usefully, write-behavior-focused-unit-tests, write-property-based-tests, speed-up-slow-test-suites
  version: '1.0'
  provenance: original
---

# Run mutation testing

End state: the important logic has no unexplained survivors, changed code is checked on each pull request in minutes, and a poor result can fail the build.

## Workflow

1. **Require a green, stable, order-independent suite.** A flaky test kills mutants by accident, and the score becomes noise.
2. **Begin with one module where a wrong answer costs money**: pricing, permissions, date arithmetic. Leave out DTOs, wiring, logging and generated code.
3. **Run on that scope.**

   ```bash
   npx stryker run --mutate "src/pricing/**/*.ts"
   mvn -DwithHistory test-compile org.pitest:pitest-maven:mutationCoverage -DtargetClasses='com.shop.pricing.*' -Dthreads=4
   mutmut run "shop.pricing*" --exit-code
   ```

   PIT uses one thread unless told otherwise.
4. **Sort results in this order.**

   | Result | Meaning | Action |
   |---|---|---|
   | No coverage | Nothing executes the line | Ordinary test gap. Fix first |
   | Survived | Executed, and nobody checked | Add or tighten an assertion |
   | Survived, equivalent | No observable difference exists | Mark ignored, with the reason |
   | Timeout | Usually an endless loop; counts as detected | None, unless there are many: then the limit is too short |

5. **For each survivor ask "which rule would this break for a user?"** and write that test. If no rule breaks, the code may be unnecessary, and deleting it is a valid fix.
6. **Make CI incremental.** Stryker: `--incremental`, with `reports/stryker-incremental.json` kept between runs. PIT: history. On pull requests, mutate changed files only and leave the complete run to a weekly job.
7. **Turn on failure explicitly.** Stryker's `thresholds.break` is `null` by default and mutmut exits 0 whatever survived, so an unconfigured job is always green. Set `break`, PIT's `mutationThreshold` or mutmut's `--exit-code`.

## Reading survivors

- **`>` changed to `>=` survives**: there is no test at the boundary itself. This is the most common and most valuable finding.
- **A removed call survives** (`audit.log(...)`, `cache.evict(...)`): the effect is unobserved. Decide whether it matters.
- **A string mutant in an error message survives**: normally ignore. Asserting on full wording makes brittle tests.
- **All mutants in one function survive**: its test probably has no assertion or replaces the function with a mock.

## Pitfalls

- **Chasing 100%.** Equivalent mutants make it unreachable. Compare a module with its own past, not with other projects.
- **Static mutants dominate the time in Stryker.** Code run at module load cannot be tied to one test, so all tests run for each mutant. Set `ignoreStatic: true` or move constants into functions.
- **Killing mutants by asserting mock calls** raises the score while the tests get worse.
- **Integration tests inside the run.** Each mutant repeats them. Limit the run to unit tests and accept that adapters are not measured.
- **Reporting the score to management** has the same effect as a coverage target.

## Verify

- Delete an assertion from a scoped test. The score drops, and the job fails if it crosses the threshold.
- Take three fixed bugs from history, reintroduce them, and confirm that the improved tests fail.
- The pull-request job ends within the time the team already waits for other checks.

## References

- [Stryker configuration](https://stryker-mutator.io/docs/stryker-js/configuration/)
- [Stryker incremental mode](https://stryker-mutator.io/docs/stryker-js/incremental/)
- [PIT Maven quick start](https://pitest.org/quickstart/maven/)
- [mutmut](https://github.com/boxed/mutmut)
