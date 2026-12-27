---
name: reduce-incremental-build-times
description: Speed up the edit-build-run loop by finding why small changes rebuild too much and which steps cannot run in parallel. Use when a one-line change takes minutes, when a build with no changes still does work, when linking dominates, or when builds slow down as the codebase grows. Not for sharing results between machines; see configure-remote-build-caching.
license: MIT
metadata:
  subcategory: startup
  technologies: ninja, cmake, cargo, gradle, typescript
  stage: optimize
  level: senior
  environment: any
  tools: ninja, cargo, clang, hyperfine
  outputs: build scenario timings, dependency fixes, faster linker setup
  related: reduce-cpp-compile-times, shrink-rust-build-times-and-binaries, manage-gradle-build-performance, speed-up-typescript-type-checking, configure-remote-build-caching
  version: '1.0'
  provenance: original
---

# Reduce incremental build times

Optimise the edits people make, not the clean build. The two have different causes and often opposite remedies.

## Baseline

Script four scenarios, five runs each, and keep the script in the repository:

| Scenario | Should be |
|---|---|
| Nothing changed | Around a second; no actions run |
| Body edit in a leaf file | One compile, one link |
| Edit to the most-included or most-imported file | Your worst case |
| Switching branches and back | Close to nothing, if outputs are content-hashed |

```bash
hyperfine --prepare 'echo "// $(date +%s%N)" >> src/leaf.cpp' 'ninja -C build app'
git checkout -- src/leaf.cpp
```

Take the list of files to test from the most frequently edited ones in `git log`.

## Workflow

1. **Fix the no-op build first.** Anything it does is added to every other build. Ask why it ran:
   - `ninja -d explain` names the dirty input
   - `CARGO_LOG=cargo::core::compiler::fingerprint=info cargo build`
   - `gradle build --info`, looking for "not up-to-date because"

   Usual culprits: a generated timestamp or git hash, a rule with an undeclared or missing output, a script that rewrites identical files.
2. **Stop identical outputs from spreading.** Write generated files only when content differs, and set `restat = 1` on the Ninja rule, so dependents are not rebuilt.
3. **Reduce fan-out.** Rank files by dependents times change frequency. Split those: move declarations away from volatile code, hide implementation behind an interface, stop re-exporting everything from one index file.
4. **Look at the critical path**, not the sum of work. `cargo build --timings`, a Gradle build scan or Ninja's log viewed as a trace shows long stretches with one busy core. Break up the module that everything waits for.
5. **Replace the linker** when linking dominates: `lld` or `mold` on Linux, with split debug information. The linker reruns on every edit, so it often gives the biggest win for a line of configuration.
6. **Defer checks that need not block running**: type checking, linting and full optimisation can run beside the build.

## Pitfalls

- **Faster but wrong.** Removing a dependency edge that is real gives stale binaries, and people then clean out of habit, which costs more than you saved. `ninja -t missingdeps` finds generated inputs that nobody declared.
- **Timestamps after `git checkout`** mark unchanged files as new for tools based on modification time.
- **Unity builds and precompiled headers** speed up clean builds and can slow incremental ones, because one edit recompiles the whole group.
- **IDE and terminal using different flags** invalidate each other's outputs. Give each its own build directory.
- **Antivirus and file indexing** on the build directory. Exclude it and measure again.

## Verify

- The scenario script before and after on the same machine, as median and spread.
- Correctness: after 50 random real commits applied incrementally, the binary equals one from a clean build, or the test results agree.
- Action count for the leaf edit is what the dependency graph predicts.
- Record the four numbers weekly in CI. Build times creep, and no single commit looks guilty.

## References

- [Ninja manual](https://ninja-build.org/manual.html)
- [Cargo: build timings](https://doc.rust-lang.org/cargo/reference/timings.html)
- [mold linker](https://github.com/rui314/mold)
- [Clang: -ftime-trace](https://clang.llvm.org/docs/ClangCommandLineReference.html)
