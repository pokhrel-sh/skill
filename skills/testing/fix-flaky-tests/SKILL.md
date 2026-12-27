---
name: fix-flaky-tests
description: Reproduce, classify and permanently fix a test that passes and fails on the same commit, and decide whether the test or the product is at fault. Use when a test fails one run in twenty, passes alone but fails in the suite, fails only in parallel or on slow runners, or a retry was added and nobody knows why. Not for managing many flaky tests as a backlog; see quarantine-and-track-flaky-tests.
license: MIT
metadata:
  subcategory: reliability
  technologies: any, pytest, go, rspec, playwright
  stage: debug
  level: mid
  environment: any
  tools: pytest, go test, ci history
  outputs: reproduction command with failure rate, root cause, fix verified by repeat runs
  related: quarantine-and-track-flaky-tests, debug-heisenbugs-and-intermittent-failures, debug-ci-only-failures, test-time-and-randomness-deterministically, write-stable-playwright-tests
  version: '1.0'
  provenance: original
---

# Fix flaky tests

End state: a command that makes the test fail often, a cause expressed as two events whose order was not guaranteed, and enough clean repeats to believe the fix.

## Workflow

1. **Collect the failures before touching the code.** Same message each time or several? Same runner type, hour, shard, neighbouring tests? Two messages mean two problems.
2. **Measure the rate** in conditions close to CI:

   ```bash
   pytest tests/test_sync.py::test_push --count=200 -x          # pytest-repeat
   go test -run '^TestPush$' -count=200 -failfast -race ./sync
   npx playwright test push.spec.ts --repeat-each=50 --workers=4
   ```

3. **If it never fails alone, suspect order.** Take the seed from the failing CI job and replay the entire order: `pytest --randomly-seed=N`, `go test -shuffle=N`, `rspec --seed N`. Then find the polluter by bisection: `rspec --bisect --seed N`, or `detect-test-pollution --failing-test TEST_ID --tests tests` for pytest.
4. **If it still passes, starve it.** Run in a container with `--cpus=0.5`, or beside a CPU hog. Slow runners widen every timing window.
5. **Classify, then fix the cause.**

   | Evidence | Cause | Fix |
   |---|---|---|
   | Fails only after a certain test | Leaked global, environment variable, row | Restore state in the polluter, not in the victim |
   | Fails only in parallel | Shared port, file, account or row | Unique resource per worker |
   | Fails under CPU limits | Fixed sleep or short timeout | Wait on the condition, with a generous upper limit |
   | Lists in a different order | Query without `ORDER BY`, hash iteration | Sort, or compare as sets |
   | Fails at certain times | Real clock or zone | Inject the time |
   | Same input, different result, no test cause | **Race in the product** | Fix the product |

6. **Decide the last row honestly.** Ask whether a user could trigger the same order of events. If so, file it as a defect with its production impact; the test did its job.
7. **Remove the retry, sleep or raised timeout** that covered it.

## How many clean repeats

At an old failure rate `p`, run at least `3/p` times without failure under the conditions of step 2. For 5% that is 60 runs, and for 0.5% it is 600. Ten green runs of a 5% flake happen 60% of the time with no fix at all.

## Pitfalls

- **Longer sleeps lower the rate** and slow everyone. They also hide the case in which the event never happens.
- **Cleanup in the victim** makes this test pass while the polluter goes on to break the next one.
- **Rerunning until it is green in the fixing pull request** proves nothing. Attach the repeat-run output.
- **Teardown that is skipped after a failure** produces a chain in which only the first failure is real. Read the earliest one.
- **Asserting that something is absent immediately after an action** passes or fails by speed. Wait for a positive sign that processing ended.

## Verify

- The reproduction command failed before the change and gives `3/p` clean runs after it.
- Undo only the fix while keeping the new waits. The failure returns.
- Two weeks later, CI history shows no pass-after-fail for this test on one commit.

## References

- [Google: flaky tests and how we mitigate them](https://testing.googleblog.com/2016/05/flaky-tests-at-google-and-how-we.html)
- [pytest: flaky tests](https://docs.pytest.org/en/stable/explanation/flaky.html)
