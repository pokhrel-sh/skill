---
name: implement-core-optimization-passes
description: Implement and order the optimisations that matter most, namely constant folding, dead code elimination, value numbering, inlining and loop-invariant code motion, without miscompiling. Use when optimised code gives different results, passes undo each other, folding hangs, or you must choose which passes to write first. Not for passes in LLVM's own framework; see write-llvm-passes.
license: MIT
metadata:
  subcategory: middle
  technologies: any
  stage: implement
  level: senior
  environment: any
  tools: differential fuzzer, alive2
  outputs: pass pipeline, legality rules, differential tests, benchmark results
  related: design-ssa-intermediate-representation, implement-dataflow-analysis, fuzz-compilers-differentially, write-llvm-passes, verify-programs-with-smt-solvers
  version: '1.0'
  provenance: original
---

# Implement core optimization passes

End state: a short pipeline with measured benefit per pass, each rewrite justified by a stated legality condition, and an automatic way to find miscompilations.

## Workflow

1. **Build the safety net first**: a switch to stop after N rewrites (`--opt-limit=N`), verification after each pass, and a differential test between unoptimised and optimised output. With the limit you can bisect a miscompile to one rewrite in minutes.
2. **Implement in this order**, measuring after each:
   1. Local simplification while building instructions (folding, identities). Cheap, and shrinks everything downstream.
   2. Dead code elimination by marking from effects: stores, calls, returns, traps. Whatever is not reached is dead, including cycles of phis that use counts never remove.
   3. Inlining, bottom-up over the call graph. It is the largest single win because it exposes the others.
   4. Conditional constant propagation and control-flow cleanup.
   5. Global value numbering over the dominator tree.
   6. Loop-invariant code motion, then load and store elimination with alias information.
3. **Order**: simplify the callee before inlining it, clean up after, then loops, and finish with another cleanup.
4. **Define a canonical form** and write it down: constants on the right, `x - c` as `x + (-c)`, one comparison direction. Without it, value numbering misses equal expressions and two rules can rewrite each other forever.
5. **Tune the inliner on the total size** and on benchmark time together. Begin with "always inline if the body is smaller than the call sequence, or if it has a single caller", then add a budget.

## Decisions

Is the rewrite legal?

| Operation | Condition |
|---|---|
| Move an instruction out of a loop | It cannot trap or have effects, *or* it runs on each iteration anyway. A division under an `if` stays |
| Move a load out of a loop | Also no store or call in the loop that may alias, and the address is valid even if the loop runs zero times |
| Remove an unused operation | No trap that the language defines as observable |
| Merge equal calls | Function is pure and does not depend on memory written between them |
| Delete an empty infinite loop | Only if the language says that loops make progress. C++ does with exceptions; Rust and Java do not |

## Pitfalls

- **Floating point**: `x + 0.0` is not `x` for `-0.0`, `x * 0` is not `0` for NaN and infinity, and addition is not associative. Allowed: `x * 1.0`, `x - 0.0`.
- **Folding on the host** uses the host's rules. Overflowing signed arithmetic in a C++ compiler is undefined *in the compiler*, `INT_MIN / -1` crashes it, and library functions such as `sin` differ between platforms.
- **Integer identities with overflow**: `(x * 2) / 2` equals `x` only if overflow is undefined. `x + 1 > x` likewise.
- **Reused flags.** After merging two instructions, or hoisting one, drop "no overflow" and "nonnull" facts that held for only one of them.
- **Increasing register pressure.** Hoisting cheap values and merging distant ones causes spills. Exclude constants and address computations from hoisting, or rematerialise.
- **Fixed-point loops without a limit** hide a ping-pong pair of rules until a customer's file hangs. Assert on the number of rounds in debug builds.

## Verify

- Thousands of random programs per night give the same output with no passes, each pass alone, and the full pipeline.
- Each peephole rule is proven by an SMT query or by exhaustive evaluation at 4 and 8 bits, including the undefined cases.
- For each pass record the run-time gain, code size and compile time on the benchmark set. Remove those that do not pay.
- Running the pipeline a second time changes almost nothing.

## References

- [Alive2: translation validation](https://github.com/AliveToolkit/alive2)
- [LLVM InstCombine contributor guide](https://llvm.org/docs/InstCombineContributorGuide.html)
- [Clang and LLVM pass list](https://llvm.org/docs/Passes.html)
