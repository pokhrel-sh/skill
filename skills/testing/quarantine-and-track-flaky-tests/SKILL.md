---
name: quarantine-and-track-flaky-tests
description: Run a flaky-test policy that detects flakes from CI data, moves them out of the merge gate without losing the signal, and forces repair or deletion by a date. Use when developers rerun CI by habit, retries hide real races, the skipped-test list only grows, or leadership asks how unreliable the suite is. Not for repairing one particular test; see fix-flaky-tests.
license: MIT
metadata:
  subcategory: reliability
  technologies: ci/cd, junit xml, pytest, playwright
  stage: operate
  level: senior
  environment: ci
  tools: ci system, junit reports, issue tracker
  outputs: flake detection query, quarantine list with owners and expiry, weekly report
  related: fix-flaky-tests, define-release-validation-gates, speed-up-ci-pipelines, choose-test-portfolio-by-risk
  version: '1.0'
  provenance: original
---

# Quarantine and track flaky tests

End state: a red build means a problem in the change, every quarantined test has an owner and a deadline, and the number of them is limited.

## Workflow

1. **Define a flake as data**: the same test, on the same commit, with both a pass and a fail. Retries on one job and reruns of the whole job both count. A test that fails on many commits is broken, not flaky.
2. **Store every attempt.** Upload JUnit XML from all runs, with commit, attempt number, shard and runner type. Many reporters write only the last attempt, which erases the evidence. Maven Surefire with `-Dsurefire.rerunFailingTestsCount=2` records `flakyFailure` elements; Playwright reports the status `flaky`.
3. **Rank by harm**: failures on unrelated changes multiplied by the time lost per failure. Usually a few tests cause most of the reruns.
4. **Quarantine automatically above a threshold**, for example three flakes in seven days on the main branch, and open an issue assigned through the code-owners file.
5. **Keep running quarantined tests** in a separate non-blocking job. Skipping them stops the data, so nobody can tell whether a fix worked.

   ```bash
   pytest -m "not quarantine"
   pytest -m quarantine --junitxml=quarantine.xml || true
   npx playwright test --grep-invert @quarantine
   ```

6. **Set an expiry of about 14 days.** At that point the owner fixes it, deletes it, or asks for one extension with a reason. An expired marker fails the build of the owning team, not everybody's.
7. **Cap the list** at, say, 1% of the suite or ten per team. At the cap, a new entry requires removing an old one.
8. **Return a test** after enough clean runs in the quarantine job: at least `3/p` for its earlier failure rate `p`.

## Retry policy

A retry trades detection for quiet. With two retries, a product race that fails 30% of runs still passes 97% of the time (`1 - 0.3^3`). So:

- Allow at most one retry, only for browser and network tests, and report each retried pass.
- Never retry unit tests.
- Limit retries to infrastructure messages where the runner allows it: `--only-rerun "ConnectionResetError"` in pytest-rerunfailures, `retry.condition` in Vitest 4.1 or later.
- Fail fast when dozens of tests fail together. That is a broken build, and retrying it wastes the fleet.

## Pitfalls

- **Quarantining the only test for a critical path** leaves it uncovered. Block that, or require a replacement check first.
- **`-m` in `addopts` is overridden by `-m` on the command line.** Someone running `pytest -m slow` includes quarantined tests again. Deselect them in a `conftest.py` hook if that matters.
- **An empty selection** makes pytest exit with code 5. The job fails when the list reaches zero.
- **Blaming the author of the failing pull request.** Route by test ownership.
- **Tracking only the count of flaky tests.** Use the share of main-branch commits that went green on the first attempt; it is what developers feel.

## Verify

- Add a test that fails at random 20% of the time. It is detected, quarantined and assigned with no human action.
- For any quarantined test, the owner, date and issue can be found in one step.
- First-attempt green rate on the main branch rises month over month, and median time in quarantine stays below the expiry.

## References

- [pytest-rerunfailures](https://github.com/pytest-dev/pytest-rerunfailures)
- [Playwright test retries](https://playwright.dev/docs/test-retries)
- [Maven Surefire: rerun failing tests](https://maven.apache.org/surefire/maven-surefire-plugin/examples/rerun-failing-tests.html)
