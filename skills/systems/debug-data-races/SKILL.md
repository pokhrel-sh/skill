---
name: debug-data-races
description: Find and fix data races in C, C++, Go and Rust with ThreadSanitizer, reading reports and choosing the right repair. Use when results differ between runs, a crash vanishes under a debugger or with logging, code works on x86 but fails on ARM, or TSan prints WARNING ThreadSanitizer data race. Not for hangs; see debug-deadlocks-in-native-code.
license: MIT
metadata:
  subcategory: concurrency
  technologies: c, c++, go, rust, threadsanitizer
  stage: debug
  level: senior
  environment: any
  tools: threadsanitizer, helgrind
  outputs: race report, fix, stress test
  related: find-memory-bugs-with-sanitizers, use-atomics-and-memory-ordering, test-concurrent-code-systematically, choose-synchronization-primitives, record-and-replay-with-rr
  version: '1.0'
  provenance: original
---

# Debug data races

End state: each reported race is understood as two specific accesses without a happens-before edge, the missing edge is added, and the scenario runs in CI under a race detector.

## Workflow

1. Build **everything** with TSan, including dependencies you can rebuild, and keep optimisation on so timing stays realistic:

   ```bash
   cmake -B build-tsan -DCMAKE_BUILD_TYPE=RelWithDebInfo \
     -DCMAKE_CXX_FLAGS="-fsanitize=thread -g -fno-omit-frame-pointer" \
     -DCMAKE_EXE_LINKER_FLAGS="-fsanitize=thread"
   ```

   For Go use `go test -race`; for Rust, nightly with `-Zsanitizer=thread -Zbuild-std`.

2. Run the workload that fails. Two racing accesses need not collide in time: TSan reports any conflicting pair unordered by happens-before that it observes. So broad coverage matters more than many repetitions, but code that never runs is never checked.

3. Read a report from the bottom up. First where the threads were created, then the two stacks ("Write of size 8" and "Previous read of size 8"), then "Location is heap block allocated by" or "global". Name the variable and the rule that was *supposed* to protect it.

4. Classify and repair:

   | Shape | Repair |
   |---|---|
   | Check-then-act on a shared container | Hold one lock across both steps. Making each step atomic leaves the logic race |
   | Stop flag or progress counter | `std::atomic`, relaxed for counts, release/acquire if it publishes data |
   | Object published through a plain pointer | Release store, acquire load |
   | Read of `size()` or `empty()` outside the lock | Move it inside. It is not harmless |
   | Destructor against a worker still running | Join before members die; declare the thread member last |
   | `vptr` race | A thread started in a base constructor calls a virtual method |

5. Re-run until clean, then keep the test and the TSan job.

## Reading odd output

- `failed to restore the stack` for the older access: raise `TSAN_OPTIONS=history_size=7`.
- `unexpected memory mapping` or a shadow memory error at startup: the kernel's ASLR entropy is above what this toolchain supports. Use a newer Clang or GCC, or set `vm.mmap_rnd_bits=28` on the CI host.
- Races only inside uninstrumented libraries (OpenMP runtime, a vendor `.so`): their synchronisation is invisible. Rebuild them, or suppress by library with `called_from_lib:` and note why.
- TSan does not model `atomic_thread_fence`, so fence-based code yields false reports. GCC warns with `-Wtsan`. Put the ordering on the atomic operation itself in sanitizer builds.

## Pitfalls

- A "benign" race on an `int` is still undefined behaviour in C and C++. Compilers may re-read the variable or hoist it out of a loop, turning `while (!done)` into an infinite loop at `-O2`.
- `volatile` silences nothing and orders nothing between threads.
- TSan and ASan cannot be combined in one binary. Budget for two builds.
- Expect roughly 5-15x slowdown and 5-10x memory, enough to trip timeouts that then look like new failures. Scale them in the TSan job.
- Go's detector stops at 8,128 live goroutines, so load tests need a smaller concurrency.
- Code clean under TSan on x86 can still have an ordering bug if it uses relaxed atomics wrongly: that is not a data race, and x86 hardware hides it.

## Verify

- Reintroduce the bug and confirm the CI job fails. A TSan job that links an uninstrumented object passes silently.
- Set `TSAN_OPTIONS=halt_on_error=1:exitcode=66` so a report cannot scroll past.
- Run the original failing scenario without the sanitizer several hundred times, on ARM hardware if you ship there.

## References

- [ThreadSanitizer (Clang)](https://clang.llvm.org/docs/ThreadSanitizer.html)
- [TSan flags](https://github.com/google/sanitizers/wiki/ThreadSanitizerFlags)
- [Go race detector](https://go.dev/doc/articles/race_detector)
