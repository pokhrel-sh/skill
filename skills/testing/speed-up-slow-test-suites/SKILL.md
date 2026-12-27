---
name: speed-up-slow-test-suites
description: Cut test suite time by profiling where it goes and then fixing setup, database, parallelism and shard balance in the order that pays. Use when the suite takes 30 minutes, adding workers made it no faster, one shard finishes long after the others, collection or imports are slow, or developers stopped running tests locally. Not for caching, build steps or runner setup; see speed-up-ci-pipelines.
license: MIT
metadata:
  subcategory: reliability
  technologies: pytest, jest, vitest, postgresql
  stage: optimize
  level: mid
  environment: ci
  tools: pytest, pytest-xdist, pytest-split, vitest
  outputs: time breakdown, ranked fixes with before and after timings, balanced shards
  related: speed-up-ci-pipelines, structure-pytest-fixtures, test-database-code-and-migrations, structure-jest-and-vitest-suites, run-integration-tests-with-testcontainers
  version: '1.0'
  provenance: original
---

# Speed up slow test suites

End state: a recorded breakdown before and after, the same tests executed as at the start, and a feedback time the team agreed on.

## Baseline

Record three figures from the same machine type: wall time, summed test time, and number of tests **executed**. Then divide the time:

```bash
time pytest --collect-only -q | tail -1              # collection and imports
pytest --durations=30 --durations-min=0.5            # setup, call and teardown separately
python -X importtime -c "import shop" 2> import.log  # sort by the cumulative column
npx vitest run                                       # read the Duration line: environment, import, tests
```

Ratio of summed time to wall time is the effective parallelism. If eight workers give 2.5, more workers will not help.

## Workflow

In order of usual return:

1. **Remove waiting.** Search for sleeps, real retries with backoff, and timeouts to unreachable hosts. A test that takes almost exactly 5.0 or 30.0 s is waiting on something.
2. **Make setup cheap.** Widen the scope of read-only fixtures. Build the schema once and clone a template database per worker.
3. **Cut costs that only security needs.** Password hashing at production strength often dominates tests that create users: use the minimum bcrypt cost, or Django's `MD5PasswordHasher`, in test settings only.
4. **Relax durability** on the test database: `fsync=off`, `synchronous_commit=off`.
5. **Parallelise inside the machine.** `pytest -n auto` counts physical cores and does not know the container's CPU quota, so set `-n` to the quota. If durations vary, use `--dist worksteal`; if expensive module fixtures are rebuilt in every worker, `--dist loadscope`.
6. **Shard across machines by recorded time**, not by file count. For pytest-split: `pytest --store-durations` on the main branch, then `pytest --splits 4 --group 1`. Playwright splits by file unless `fullyParallel` is on.
7. **Move tests to a lower level** when a browser test checks a rule.
8. **Select by change** on pull requests (`vitest --changed origin/main`, `jest --changedSince=origin/main`), with the full suite on merge. Selection by import graph misses changes in config, SQL files and dynamic imports.

## When to stop sharding

Wall time is roughly `setup + max(longest unit, tests / shards)`. With 3 minutes of setup and 24 of tests, going from 4 to 8 shards saves 3 minutes and adds 12 machine-minutes of setup. One 6-minute file makes any count above 4 pointless, so split that file first.

## Pitfalls

- **Isolation turned off for speed** (`isolate: false`, one shared browser context) creates order dependence. Measure the gain first, and shuffle afterwards.
- **Too many workers.** Past the memory limit the kernel kills one, and pytest-xdist reports `worker 'gw3' crashed`. That is not a test failure.
- **Coverage in every job.** Measure its overhead and collect it in one job if it is high. coverage.py's `sysmon` core is cheaper: default on Python 3.14, opt-in on 3.12 and 3.13, where it cannot measure branches.
- **Quicker because fewer tests ran.** A changed pattern or a crashed shard looks like success.
- **Average shard time** is irrelevant. Only the slowest one matters.

## Verify

- The number of executed tests equals the baseline, less those deleted on purpose.
- Five runs before and five after: compare medians and the worst case.
- Shards finish within about 10% of one another.
- A planted defect still fails the suite.

## References

- [pytest-xdist distribution modes](https://pytest-xdist.readthedocs.io/en/stable/distribution.html)
- [Vitest: improving performance](https://vitest.dev/guide/improving-performance)
- [PostgreSQL non-durable settings](https://www.postgresql.org/docs/current/non-durability.html)
