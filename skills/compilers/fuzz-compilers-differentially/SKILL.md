---
name: fuzz-compilers-differentially
description: Find miscompilations and compiler crashes by generating programs, comparing compilers or optimisation levels, and reducing failures to minimal cases. Use when a program behaves differently at -O0 and -O2, when a new optimisation pass needs evidence of correctness, or when a reducer keeps shrinking the test into undefined behaviour. Not for fuzzing parsers of untrusted input; see fuzz-test-parsers-and-apis.
license: MIT
metadata:
  subcategory: verification
  technologies: csmith, llvm, gcc, c
  stage: test
  level: senior
  environment: linux
  tools: csmith, yarpgen, cvise, alive-tv
  outputs: fuzz harness, reduced reproducers, bug buckets
  related: implement-core-optimization-passes, write-llvm-passes, prevent-c-undefined-behavior, fuzz-test-parsers-and-apis, write-property-based-tests
  version: '1.0'
  provenance: original
---

# Fuzz compilers differentially

End state: an unattended loop that turns random programs into small, valid, deduplicated reproducers.

## Choose the oracle

| You have | Oracle |
|---|---|
| Another implementation of the language | Compare outputs across compilers |
| One compiler with an interpreter or `-O0` | Compare against that |
| No second mode | Metamorphic: insert dead code or equivalent rewrites, expect unchanged output |
| A local LLVM IR rewrite | Translation validation: `alive-tv src.ll tgt.ll` |

Alive2 proves an individual function transformation within its bounds (it unrolls loops only so far and may time out), so it complements execution and does not replace it.

## Workflow

1. **Generate programs free of undefined behaviour.** Csmith and YARPGen are built for that in C and C++. For your own language, generate from the type system and track initialisation, bounds and overflow as you go.

   ```bash
   csmith > t.c
   gcc -w -O0 -I "$CSMITH_INCLUDE" t.c -o ref
   clang -w -O2 -I "$CSMITH_INCLUDE" t.c -o opt
   timeout 10 ./ref > ref.txt; timeout 10 ./opt > opt.txt
   cmp ref.txt opt.txt
   ```

2. **Classify each outcome separately**: compiler crash, compiler hang, wrong output, runtime timeout. Generated programs may legitimately run forever, so a timeout on both sides is discarded.
3. **Vary the flags as well as the programs.** Random pass orders and target features reach code that `-O2` never does.
4. **Reduce automatically** with C-Vise or C-Reduce and a strict interestingness script (below).
5. **Bucket before reporting.** For crashes, use the assertion text and top frames. For wrong code, bisect the pass: `clang -mllvm -opt-bisect-limit=N` finds the first N at which the output turns bad.
6. **Add every reduced case to the regression suite**, with the expected value checked at run time.

## The interestingness test

Most wasted days come from a reducer that slides from a real bug into an invalid program. The script must return 0 only if all of these hold:

- The file compiles with `-Wall` and shows none of the warnings you list as fatal, such as uninitialised use, missing return or a call to an undeclared function.
- Builds with `-fsanitize=undefined` and `-fsanitize=address` run without a report.
- The reference output is the same from two independent compilers at `-O0`.
- The suspect build still produces the *original* kind of failure, with the same assertion text or the same differing output.

## Pitfalls

- **Floating point differences are rarely bugs**; contraction into FMA alone changes results. Exclude floats, or fix `-ffp-contract=off` and compare exactly.
- **One frequent bug hides the rest.** Disable the affected pass, or filter its signature, until it is fixed.
- **Large programs find more per run, small ones reduce faster.** Tune size by unique bugs per CPU hour, not by programs per second.
- **Uninitialised padding or printed addresses** make output nondeterministic. Run each binary twice, and drop programs that disagree with themselves.

## Verify

- Seed a known bug: revert an old fix, or flip a comparison in a pass. The harness must find and reduce it within its usual budget. A fuzzer that has never found anything is unproven.
- Track coverage of the pass under test. Flat coverage with zero hits means the generator never produces its input shape.
- Reproduce every report from a clean checkout using only the reduced file and the command line.

## References

- [Csmith](https://github.com/csmith-project/csmith)
- [YARPGen](https://github.com/intel/yarpgen)
- [C-Vise](https://github.com/marxin/cvise)
- [Alive2](https://github.com/AliveToolkit/alive2)
