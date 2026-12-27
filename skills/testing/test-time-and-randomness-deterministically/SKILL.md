---
name: test-time-and-randomness-deterministically
description: Make code that depends on clocks, timers, time zones, UUIDs or random numbers reproducible in tests, including DST and leap-day cases and fake-timer hangs. Use when tests fail at midnight, on the 31st, in another time zone or once in a hundred runs, when fake timers freeze a test, or when a sleep is used to wait for expiry. Not for general flake hunting; see fix-flaky-tests.
license: MIT
metadata:
  subcategory: unit
  technologies: python, javascript, go, java
  stage: test
  level: mid
  environment: any
  tools: time-machine, vitest, testing/synctest
  outputs: injected clock and random source, boundary-date tests, printed seeds
  related: fix-flaky-tests, structure-jest-and-vitest-suites, structure-pytest-fixtures, write-property-based-tests, design-testable-architecture
  version: '1.0'
  provenance: original
---

# Test time and randomness deterministically

End state: no test reads the real clock or an unseeded generator, awkward dates are explicit cases, and any random failure prints what is needed to replay it.

## Workflow

1. **Prefer a parameter over a patch.** `is_expired(token, now)` needs no tool. Inject a clock (`java.time.Clock`, a `now` function) where code reads time several times, and a generator instance (`random.Random(seed)`, `numpy.random.default_rng(seed)`) for randomness.
2. **Patch globally only for code you cannot change**, and know what each tool leaves real (table below).
3. **Advance, never sleep.** Set the time to one unit before expiry and assert valid, then to expiry and assert the documented side. This also settles whether the bound is inclusive.
4. **Pin the zone twice.** Run the suite once with `TZ=UTC` and once with a zone that has DST and a large offset, such as `TZ=Pacific/Auckland`. Code that calls "today" in the wrong zone fails there.
5. **Add the calendar cases explicitly**: 29 February, the 31st plus one month, the last week of December (ISO week-year), and both DST changes. For `America/New_York` on 8 March 2026, 02:30 does not exist; on 1 November 2026, 01:30 occurs twice.
6. **Print the seed on every run**, and accept it as input. pytest-randomly prints `Using --randomly-seed=N` and replays it with that flag or `=last`.

## What stays real

| Tool | Surprise |
|---|---|
| time-machine | `time.monotonic()` and `perf_counter()` keep running. Naive datetimes are taken as UTC, so `datetime.now()` returns the local equivalent |
| freezegun | Freezes `monotonic()` too, so `while time.monotonic() < deadline` never ends. Pass `tick=True` |
| pytest-randomly | Reseeds `random`, Faker and legacy NumPy state. `uuid4`, `secrets` and `default_rng()` remain random |
| Vitest fake timers | `nextTick` and `queueMicrotask` stay real by default. Changing `process.env.TZ` has no effect in the `threads` pool |
| Any in-process tool | The database, subprocesses and other services use the true time |

Within one PostgreSQL transaction `now()` returns the transaction's start time, so rows inserted by a test that wraps itself in a transaction share an identical timestamp and their `ORDER BY created_at` is arbitrary.

## Fake timers with promises

`vi.advanceTimersByTime(1000)` fires the callback but does not let awaited work in between proceed, so chained timers seem stuck. Use `await vi.advanceTimersByTimeAsync(1000)`, or the Jest method of the same name. Restore real timers in `afterEach`; a leaked fake clock makes the following tests time out.

In Go 1.25 and later, `synctest.Test` runs goroutines in a bubble whose clock jumps forward when all are durably blocked. Waiting on a mutex or a real socket is not durable blocking, so the clock never moves; use `net.Pipe` or an in-memory connection.

## Pitfalls

- **Fixing the seed permanently.** The test then checks one sample. Vary it per run and log it, unless the exact output is the assertion.
- **`assert abs(now - created) < 1s`** fails under load. Compare with the injected instant.
- **`created_at + timedelta(days=1)`** as an expected value on an aware local datetime ignores DST in Python. Build the expected literal by hand.
- **Set order as hidden randomness.** Python string hashing varies per process. Replay with `PYTHONHASHSEED`.

## Verify

- The suite passes under a machine clock set to 31 December 23:59:50, for example with `faketime` on Linux.
- Fifty repeats with different seeds pass, and one forced failure replays from the printed seed.
- `grep -rnE "sleep\(|datetime\.now\(\)|Date\.now\(\)" tests` returns only justified lines.

## References

- [time-machine usage](https://time-machine.readthedocs.io/en/latest/usage.html)
- [Go testing/synctest](https://pkg.go.dev/testing/synctest)
- [Vitest fakeTimers options](https://vitest.dev/config/faketimers)
