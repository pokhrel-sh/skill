---
name: interpret-coverage-usefully
description: Read, configure and gate on code coverage so the number means something, fixing missing files, missing subprocesses and per-package undercounting, and using it to find gaps instead of prove quality. Use when coverage is 90% but bugs escape, the percentage drops after deleting code, some files never appear in the report, or a team wants a coverage gate. Not for measuring whether assertions catch faults; see run-mutation-testing.
license: MIT
metadata:
  subcategory: strategy
  technologies: coverage.py, vitest, jest, go
  stage: test
  level: mid
  environment: ci
  tools: coverage.py, diff-cover, go cover, vitest
  outputs: corrected coverage config, changed-line gate, reviewed list of uncovered branches
  related: run-mutation-testing, add-tests-to-untested-legacy-code, choose-test-portfolio-by-risk
  version: '1.0'
  provenance: original
---

# Interpret coverage usefully

End state: the denominator includes all production code, the gate looks at changed lines, and people read the uncovered list rather than the percentage.

## What the number cannot say

Covered means executed. A test with no assertion covers as much as a good one. So coverage is strong evidence in one direction only: an uncovered branch is certainly untested.

## Workflow

1. **Fix the denominator before discussing the value.** Files that no test imports are left out by default in several tools:

   | Tool | Default | Fix |
   |---|---|---|
   | coverage.py | Only modules that were imported | Set `source` or `source_pkgs`; `pytest --cov=PACKAGE` does this |
   | Vitest 4 and later | Only files loaded in the run | Set `coverage.include: ['src/**/*.{ts,tsx}']` |
   | Jest | Only files required by tests | Set `collectCoverageFrom` |
   | Go | Each package's tests count only that package | `go test -coverpkg=./... -coverprofile=c.out ./...` |

   Expect the figure to fall. Announce it as a correction, or it will be reverted.
2. **Turn on branch coverage** (`branch = true` in coverage.py). With line coverage, `if x: y()` counts as complete although the false path never ran.
3. **Collect from child processes.** pytest-cov 7 removed its automatic subprocess hook, so upgrades can lose coverage silently. With coverage.py 7.10 or later:

   ```toml
   [tool.coverage.run]
   branch = true
   source_pkgs = ["shop"]
   patch = ["subprocess"]
   relative_files = true
   ```

   This implies parallel data files, so run `coverage combine` before reporting. For a Go binary exercised by integration tests, build with `go build -cover` and run it with `GOCOVERDIR` set.
4. **Gate on the diff.** `diff-cover coverage.xml --compare-branch=origin/main --fail-under=80` asks only about lines the author touched.
5. **Protect the total, if you must, by counting uncovered lines.** Deleting well-tested code lowers the percentage and fails an honest cleanup. Jest accepts a negative threshold, `coverageThreshold: { global: { branches: -40 } }`, meaning at most 40 uncovered.
6. **Ask which test covers a line** with contexts: `pytest --cov=shop --cov-context=test`, then `coverage html --show-contexts`. A line covered by 400 tests is incidental; one covered by a single E2E test is fragile.
7. **Review uncovered branches by consequence**: error handlers, authorisation denials, retries and rollbacks first.

## Pitfalls

- **Contexts are empty or a plugin is ignored on Python 3.14.** coverage.py uses the `sysmon` core there by default, and that core does not support dynamic contexts or plugins. Set `core = "ctrace"` for the diagnostic run.
- **A drop after a compiler or provider change.** V8 and Istanbul count branches differently. Compare only runs from the same provider.
- **`pragma: no cover` on a whole error handler.** Require a reason next to each exclusion and grep for growth.
- **Merged reports from shards that overwrite one file.** The final number is one shard's. Give each a distinct data file name.
- **100% as a target.** The last points are bought with tests of trivial code, and each such test resists later change.

## Verify

- Add an empty source file containing one function and no test. It appears at 0%.
- Remove every assertion from one test file on a branch. Coverage does not move: show this to whoever proposes coverage as a quality score.
- Submit a change with an untested branch. The gate names the line.

## References

- [coverage.py configuration](https://coverage.readthedocs.io/en/latest/config.html)
- [Vitest coverage guide](https://vitest.dev/guide/coverage)
- [Go: coverage for integration tests](https://go.dev/doc/build-cover)
- [Google: code coverage best practices](https://testing.googleblog.com/2020/08/code-coverage-best-practices.html)
