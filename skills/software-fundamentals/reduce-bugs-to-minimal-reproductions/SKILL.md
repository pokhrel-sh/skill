---
name: reduce-bugs-to-minimal-reproductions
description: Shrink a failing input, program or environment to the smallest case that still shows the same fault, by hand or with automatic reducers. Use when a bug needs a 2 GB file or the entire app, before filing an upstream issue, or when a compiler, parser or query engine crashes on large input. Not for finding which commit caused it; see bisect-regressions-with-git.
license: MIT
metadata:
  subcategory: debugging
  technologies: any
  stage: debug
  level: mid
  environment: any
  tools: shrinkray, cvise
  outputs: minimal failing case, interestingness script, issue report
  related: bisect-regressions-with-git, debug-heisenbugs-and-intermittent-failures, write-property-based-tests, fuzz-test-parsers-and-apis, triage-bug-reports
  version: '1.0'
  provenance: original
---

# Reduce bugs to minimal reproductions

End state: a case where removing any remaining piece makes the bug disappear, runnable from one command on a clean machine.

## Workflow

1. **Write the oracle first**: a script that exits 0 only when *this* bug occurs. Match a distinctive message or wrong value, and require that valid behaviour holds elsewhere:

   ```bash
   #!/usr/bin/env bash
   # interesting.sh FILE   exits 0 while the bug is still present
   set -u
   out=$(timeout 10 ./parser "$1" 2>&1)
   printf '%s' "$out" | grep -q "assertion failed: depth >= 0"
   ```

2. **Halve before trimming.** Delete half; if the bug stays, repeat, otherwise restore it and delete the other half. If both halves are needed, split finer. This is delta debugging, and it needs few steps even for large inputs.
3. **Automate it for text**:

   ```bash
   shrinkray ./interesting.sh case.json
   cvise ./reduce.sh crash.cpp        # C and C++; runs in a temp directory
   ```

   Keep the original: both tools rewrite the file in place. Shrink Ray passes the candidate path as an argument, whereas C-Vise passes none and expects your script to read the original file name from its current directory. `llvm-reduce` handles LLVM IR.
4. **Reduce the environment along with the input**: dependencies, configuration, flags, services, concurrency, data volume. Replace the database by literals and the network by a canned response. When the bug vanishes, the piece you just removed is a clue; write it down.
5. **Simplify values** once structure is minimal: short names, zero, one, empty string. Unusual values that must remain (`2147483648`, `é`, a 4,097-byte string) point straight to the cause.
6. **Rebuild from scratch.** Start an empty project, paste the case, pin versions. This catches dependence on local state.
7. **State expected and actual result**, with the specification or documentation behind the expectation.

## Decisions

- Input large, program small: automatic reducer.
- Program large, input small: copy the code path into a new file and inline outward from the failure; do not delete inward from the full app.
- Fails only in the full app: bisect configuration and middleware by turning off half at a time.
- Data is confidential: reduce first, then replace values one by one with synthetic ones while the oracle passes. Masking first often removes the trigger.
- The oracle takes over about ten seconds: speed it up before starting. Reducers call it thousands of times.

## Pitfalls

- **Slippage.** The reducer finds a different, easier crash. "Exits non-zero" is not an oracle; include the message or the top stack frame.
- **Invalid programs.** A reduced C++ file may contain undefined behaviour, and the maintainers will close the report. Have the oracle also require a clean compile with `-Wall -Werror=uninitialized` or a sanitizer pass on a second compiler.
- **Flaky oracle.** Reduction then drifts into noise. Loop inside the script until the failure probability is close to one.
- **Losing whitespace and encoding.** Pasting into an issue alters tabs, CRLF, BOM and trailing newline. Attach the file or give `xxd` output.
- **One-minimal is not smallest.** If the result still looks large, change the order of reduction, or rename and inline by hand, then rerun.
- **Stopping at "it works in isolation".** That result says the trigger is in what you removed. Add pieces back in halves.

## Verify

- Remove each remaining line or field in turn; the bug must disappear every time.
- Someone without your repository runs it from the issue text and gets the same output.
- The reduced case fails on the original version and passes with the fix, and it is now in the test suite.
- The full original input also passes, proving that you kept the same bug.

## References

- [Shrink Ray](https://github.com/DRMacIver/shrinkray)
- [C-Vise](https://github.com/marxin/cvise)
- [The Debugging Book: reducing failure-inducing inputs](https://www.debuggingbook.org/html/DeltaDebugger.html)
- [How to create a minimal, reproducible example](https://stackoverflow.com/help/minimal-reproducible-example)
