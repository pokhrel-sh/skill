---
name: test-concurrent-code-systematically
description: Test locks, lock-free structures, async code and concurrent transactions by controlling or exploring interleavings instead of looping and hoping. Use when a race appears once a week in production, a stress test passes but the bug remains, you wrote atomics and need confidence, or assertions in spawned threads never fail the test. Not for diagnosing a race already reported in running code; see debug-data-races.
license: MIT
metadata:
  subcategory: advanced
  technologies: rust, java, kotlin, go, typescript
  stage: test
  level: senior
  environment: any
  tools: loom, shuttle, lincheck, jcstress, go race detector
  outputs: interleaving tests, race-detector job, linearizability checks
  related: debug-data-races, test-with-model-based-state-machines, debug-heisenbugs-and-intermittent-failures, choose-transaction-isolation-levels
  version: '1.0'
  provenance: original
---

# Test concurrent code systematically

End state: the smallest concurrent kernel is explored under a controlled scheduler, the rest of the suite runs under a race detector, and transaction races have deterministic two-session tests.

## Decisions

| Code | Tool | What a pass means |
|---|---|---|
| Rust atomics or locks, few threads | `loom` | All interleavings within its bounds, with some C11 behaviour not modelled |
| Rust, larger scenarios or async | `shuttle` | Random schedules only; failures replay |
| Java or Kotlin data structure | Lincheck | Operations linearizable in the scenarios explored |
| Java memory-model question | `jcstress` | Outcomes seen on this CPU. Run on ARM as well as x86 |
| Go timers, contexts, channels | `testing/synctest` | Deterministic time, not all interleavings |
| Any Go or C++ code | `-race`, ThreadSanitizer | No race on the paths that this run executed |
| Promise ordering in JavaScript | `fc.scheduler()` in fast-check | Random resolution orders; failures replay |
| SQL transactions | Two sessions stepped by the test | That exact interleaving |

## Workflow

1. **Shrink the concurrent part.** Move the shared state and its operations into a type with no I/O. Explorers grow exponentially with threads and steps: two or three threads with two or three operations each is the working range, and it is enough for most ordering bugs.
2. **State the correctness condition**: no lost update, each item delivered once, or every concurrent history equals some sequential order (linearizability).
3. **Swap primitives by build flag.** loom sees only its own types, so a leftover `std::sync::Mutex` is invisible to it:

   ```rust
   #[cfg(loom)]
   use loom::sync::{atomic::AtomicUsize, Mutex};
   #[cfg(not(loom))]
   use std::sync::{atomic::AtomicUsize, Mutex};
   ```

   Run `RUSTFLAGS="--cfg loom" cargo test --release --test loom_queue`. If it does not finish, set `LOOM_MAX_PREEMPTIONS=3` before cutting the test.
4. **Run the ordinary suite under the detector** in its own CI job: `go test -race -count=1 -cpu=1,4 ./...`. Any report is a defect, although the assertions passed.
5. **Make stress tests hostile**: release all threads from a barrier, use more threads than cores, tiny capacities, and check invariants rather than final totals only.
6. **Script database races.** Session A begins and reads; B begins, reads, writes, commits; A writes. Assert the serialization error or the correct final value. No sleeps: each step waits for the previous one, except the step expected to block, which you detect in `pg_stat_activity.wait_event_type = 'Lock'`.

## Pitfalls

- **Assertions in other threads.** A failed assertion in a Java worker thread kills only that thread, and the test passes. Collect results through a `Future` and call `get()`. In Go, `t.Fatal` from another goroutine does not stop the test; use `t.Error` and return.
- **x86 hides missing barriers** that ARM exposes. "Stress ran for hours on my laptop" does not cover weaker ordering.
- **Logging in the critical section** adds synchronisation and removes the race.
- **Go bubbles do not advance time** while a goroutine waits on a mutex or a real socket, so the test appears to hang.
- **Loom raises false alarms for `SeqCst` accesses**, which it treats as `AcqRel`. Read the trace before altering correct code.

## Verify

- Weaken one ordering, or remove one lock. The explorer reports a failing interleaving with a trace.
- The replay seed from a failing run gives the same failure every time.
- The race-detector job executes the concurrent tests, as shown by verbose output, and does not skip them.

## References

- [loom](https://docs.rs/loom/latest/loom/)
- [Lincheck](https://github.com/JetBrains/lincheck)
- [Go race detector](https://go.dev/doc/articles/race_detector)
- [fast-check race conditions](https://fast-check.dev/docs/advanced/race-conditions/)
