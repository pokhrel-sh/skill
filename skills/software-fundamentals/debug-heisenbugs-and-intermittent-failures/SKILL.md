---
name: debug-heisenbugs-and-intermittent-failures
description: Turn a rare or observer-sensitive failure into one with a measurable rate, amplify it, and capture evidence without disturbing timing. Use when a bug vanishes under the debugger or with logging added, fails once in hundreds of runs, only in release builds or only on busy machines. Not for repairing flaky test suites or live incident triage; see fix-flaky-tests and diagnose-intermittent-production-failures.
license: MIT
metadata:
  subcategory: debugging
  technologies: c, cpp, go, java, python, rust
  stage: debug
  level: senior
  environment: linux
  tools: rr, thread sanitizer, stress
  outputs: failure rate before and after, amplified reproduction, root cause explanation
  related: fix-flaky-tests, diagnose-intermittent-production-failures, test-concurrent-code-systematically, reduce-bugs-to-minimal-reproductions, prevent-c-undefined-behavior
  version: '1.0'
  provenance: original
---

# Debug heisenbugs and intermittent failures

End state: a command that fails often enough to test hypotheses, a cause that explains why observation changed the result, and statistics showing that it is gone.

## Workflow

1. **Measure the rate first.** Run a loop and record failures over runs. Without a baseline you cannot tell a fix from luck.

   ```bash
   go test -c -race -o app.test ./pkg && go run golang.org/x/tools/cmd/stress@latest ./app.test -test.run=TestSync
   for i in $(seq 1 500); do ./repro > "out.$i" 2>&1 || echo "$i" >> failures; done; wc -l failures
   ```

2. **Read the disappearance as evidence.**

   | It goes away when | Suspect |
   |---|---|
   | Logging or a breakpoint is added | Data race or ordering; I/O adds a lock and a delay |
   | Optimisation is off | Undefined behaviour, uninitialised memory, missing atomics |
   | Pinned to one core | Race between threads |
   | Run alone, not in the suite | Leaked shared state, port or file reuse |
   | Run with ASLR off or a fresh heap | Use after free, dependence on addresses |
   | Different hour or machine | Clock, time zone, DNS, disk or CPU features |

3. **Amplify along that axis.** Add CPU load with `stress-ng --cpu 0`, limit cores with `taskset -c 0,1`, insert a sleep in the suspected window, shrink pools and buffers to 1, inject latency with `tc netem`. A tenfold rate increase from a sleep at one spot nearly proves the window.
4. **Run the detectors**: ThreadSanitizer, AddressSanitizer and UBSan in separate builds, `go test -race`, and `jcstress` for Java memory-model questions. TSan reports races that did not cause a failure in this run, so a single pass is valuable.
5. **Record instead of watching.** On Linux with hardware counters, `rr record --chaos ./repro` randomises scheduling and saves the run; then `rr replay`, `watch -l variable` and `reverse-continue` go straight to the write that corrupted it. Where rr is unavailable, write events to a per-thread in-memory ring and dump it on failure.
6. **Predict before fixing**: "if this is the cause, delaying X makes it fail nearly always and swapping Y makes it never fail". Test both.

## How many clean runs prove a fix

With an old failure rate p, zero failures in n runs supports the fix at 95% confidence only when n is at least 3/p. At 1 in 500 that is 1,500 runs under the same amplified conditions.

## Pitfalls

- **A sleep or retry that "fixes" it** moved the window. Unless you can state which two events are now ordered and by what, the defect remains.
- **Sanitizer builds change timing and layout.** No report under TSan covers only the paths executed.
- **`volatile` in C or C++** does not synchronise threads. It alters code generation enough to hide the race.
- **rr runs one thread at a time**, so bugs needing true parallel weak-memory effects may never appear; switch to TSan and real hardware, ideally ARM, whose ordering is weaker than x86.
- **Core dumps show the victim.** The corrupting write occurred earlier, often in an innocent-looking neighbour object.
- **Several bugs with one symptom.** If the rate falls but not to zero, group failures by stack trace before continuing.

## Verify

- Fixed build survives 3/p runs or more in the amplified harness; the old build still fails there today.
- Remove only the fix and the failure returns.
- The deterministic version (injected delay or barrier) is committed as a test.

## References

- [rr usage](https://github.com/rr-debugger/rr/wiki/Usage)
- [ThreadSanitizer](https://clang.llvm.org/docs/ThreadSanitizer.html)
- [Go stress command](https://pkg.go.dev/golang.org/x/tools/cmd/stress)
- [Go data race detector](https://go.dev/doc/articles/race_detector)
