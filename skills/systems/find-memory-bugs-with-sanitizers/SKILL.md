---
name: find-memory-bugs-with-sanitizers
description: Set up AddressSanitizer, UBSan, LeakSanitizer, MemorySanitizer and Valgrind so memory errors in C, C++ and unsafe Rust are caught in tests, and decode their reports. Use for heap-use-after-free, heap-buffer-overflow, heisenbugs that vanish in debug builds, uninitialised reads, or CI jobs where ASan fails at startup. Not for thread races; see debug-data-races.
license: MIT
metadata:
  subcategory: debugging
  technologies: c, c++, rust, clang, gcc
  stage: test
  level: mid
  environment: any
  tools: clang, gcc, valgrind
  outputs: sanitizer build presets, CI jobs, fixed defects
  related: debug-data-races, fuzz-test-parsers-and-apis, prevent-c-undefined-behavior, harden-c-builds-with-compiler-flags, audit-rust-unsafe-code-with-miri
  version: '1.0'
  provenance: original
---

# Find memory bugs with sanitizers

End state: the first bad access is reported with allocation and free stacks, and CI runs a sanitizer matrix that fails on any finding.

## Decisions

| Suspect | Tool | Cost and limits |
|---|---|---|
| Overflow, use-after-free, double free | ASan | About 2x time; whole program should be linked with it |
| Signed overflow, bad shift, misalignment, null, bounds | UBSan | Low; combines with ASan |
| Leaks at exit | LSan, inside ASan | On by default on Linux. Apple's own Clang does not support it |
| Reads of uninitialised memory | MSan | Clang on Linux only; **every** library must be instrumented, libc++ included |
| Same, without rebuilding everything | Valgrind Memcheck | 20-50x slower; misses stack and global overflows |
| Production sampling | GWP-ASan, in TCMalloc, Android and others | Negligible cost, catches a fraction |

ASan, MSan and TSan exclude each other. Plan separate builds: ASan+UBSan, TSan, and MSan if you can afford it.

## Workflow

1. Build with optimisation on, since `-O0` can hide the bug:

   ```bash
   clang++ -g -O1 -fno-omit-frame-pointer \
     -fsanitize=address,undefined -fno-sanitize-recover=undefined \
     -D_GLIBCXX_ASSERTIONS app.cpp -o app-asan
   ```

   UBSan **prints and continues** by default, so without `-fno-sanitize-recover` the CI job stays green. For libc++ use its hardening mode instead of the `_GLIBCXX_` macro.

2. Turn on the checks that are off by default:

   ```bash
   export ASAN_OPTIONS=strict_string_checks=1:check_initialization_order=1:detect_stack_use_after_return=1:abort_on_error=1
   export UBSAN_OPTIONS=print_stacktrace=1
   ```

3. Run the unit tests, then the fuzz corpus, then a realistic scenario. Coverage decides what is found.
4. Read the report: the first line gives the type, then the access stack, then **"freed by"** and **"previously allocated by"**. For use-after-free the bug is usually a lifetime error near the *free* stack.
5. Fix the first report only and rerun. Later ones may be consequences.

## Decoding

- `0 bytes after 24-byte region`: off by one. A large distance suggests a wrong index or a stale size.
- Freed by a `vector` growth: a reference or iterator was kept across `push_back`.
- `stack-use-after-scope`: often a `string_view` or lambda capture of a temporary.
- `alloc-dealloc-mismatch`: `new[]` with `delete`, or memory allocated in another module.
- `container-overflow` that makes no sense: part of the program was built without ASan and shares `std::vector`. Rebuild it all, or set `detect_container_overflow=0` for that run.
- `odr-violation`: the same global is defined in two shared libraries.

## Startup failures

- `Shadow memory range interleaves with an existing memory mapping`, or random `DEADLYSIGNAL` loops on new kernels: ASLR entropy is too high for the toolchain. Use a newer compiler, or `sysctl vm.mmap_rnd_bits=28` on the runner.
- `ASan runtime does not come first in initial library list`: an instrumented plugin is loaded into a normal host. Preload the runtime.
- Memory limits from `ulimit -v` break it, as the shadow reserves terabytes of address space. Limit by cgroup instead.

## Pitfalls

- Custom pools and arenas hide errors. Bypass them in sanitizer builds or poison manually.
- Do not ship ASan binaries: the runtime reads environment variables and is not a hardening tool. For production use hardened allocators and `-fsanitize-trap` for selected UBSan checks.
- Freed memory stays in quarantine only until 256 MB have been freed by default; long delays between free and use can escape. Raise `quarantine_size_mb`.
- A crash that disappears under ASan with no report suggests uninitialised memory or a race. Move on to MSan, Valgrind or TSan.

## Verify

- Add a deliberate overflow behind a test flag, and confirm that the job goes red. Missing link flags and swallowed exit codes are common.
- All suppressions name an issue, and each file is reviewed on toolchain upgrades.
- The original failure is now a test that reports an error without the fix.

## References

- [AddressSanitizer](https://clang.llvm.org/docs/AddressSanitizer.html)
- [UndefinedBehaviorSanitizer](https://clang.llvm.org/docs/UndefinedBehaviorSanitizer.html)
- [MemorySanitizer](https://clang.llvm.org/docs/MemorySanitizer.html)
- [ASan runtime flags](https://github.com/google/sanitizers/wiki/AddressSanitizerFlags)
