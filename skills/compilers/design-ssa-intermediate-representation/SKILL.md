---
name: design-ssa-intermediate-representation
description: Design an SSA-based intermediate representation with a verifier, textual form, construction algorithm and defined semantics for overflow, memory and undefined values. Use when building an optimiser or JIT mid-level, when passes break each other, phi nodes get out of sync with predecessors, or leaving SSA produces wrong copies. Not for analyses on it; see implement-dataflow-analysis.
license: MIT
metadata:
  subcategory: middle
  technologies: any, llvm, mlir, cranelift
  stage: design
  level: staff
  environment: any
  tools: none
  outputs: ir specification, verifier, parser and printer, ssa builder
  related: implement-dataflow-analysis, implement-core-optimization-passes, implement-register-allocation, generate-code-with-llvm, design-bytecode-virtual-machine
  version: '1.0'
  provenance: original
---

# Design an SSA intermediate representation

End state: an IR whose rules are written down and machine-checked after each pass, and which can be printed, edited by hand and read back.

## Decisions

- **Do you need your own?** With LLVM or Cranelift as the backend, a high-level IR pays off only for optimisations that need source semantics: devirtualisation, bounds checks, reference counting, async lowering. Leave the rest to them.
- **Block parameters or phi nodes.** They are equivalent. Parameters with arguments on the jump avoid the special cases: phis must be first in a block, all read in parallel, and stay in step with the predecessor list. Prefer parameters in a new design (MLIR, Cranelift and Swift use them).
- **Graph of blocks or sea of nodes.** Ordered instructions in blocks are easier to debug and to schedule. Floating nodes make global value numbering natural, and make each side effect a dependency that you must model.
- **Memory**: keep loads and stores ordered in blocks, with an effect kind per instruction (reads, writes, traps, calls). Add memory SSA as an analysis, not in the IR itself.
- **Types**: a small set of machine types plus an opaque pointer. Attach source types as metadata if a pass needs them.

## Workflow

1. **Write the semantics of each instruction** before implementing it: overflow (wraps, traps or undefined), shift by the width or more, division by zero and `INT_MIN / -1`, NaN handling, whether it may be executed speculatively.
2. **Represent instructions in arrays indexed by id**, with each value defined by one instruction or parameter. Maintain use lists only if passes need to replace all uses often; otherwise recompute.
3. **Construct SSA directly from the AST** using Braun and others' algorithm: a map from variable to value per block, with incomplete parameters in blocks whose predecessors are not all known. *Seal* a block when its last predecessor is added; loop headers seal after the back edge. No dominance frontiers are needed.
4. **Write the verifier now**: each use dominated by its definition, one terminator at the end of each block, argument counts and types matching parameters, entry without predecessors, no references to deleted instructions. Run it after every pass in debug builds.
5. **Write printer and parser together**, so that every pass test is a text file with input and expected output.
6. **Split critical edges** before anything inserts code on an edge, and again before leaving SSA.

## Pitfalls

- **Leaving SSA with sequential copies.** Block arguments are assigned in parallel. `(a, b) = (b, a)` needs a temporary, and copies placed carelessly lose a value that is live past the edge. Sequentialise parallel copies with cycle detection.
- **Undefined values that differ per use.** If "undefined" may be a different value at each read, `x == x` can be false and transformations become unsound. Use a single poison notion with explicit freezing, or define everything.
- **Dominance in unreachable blocks** is meaningless, and passes crash there. Delete such blocks before the verifier runs.
- **Implicit conversions between widths** hide bugs until another target. Require explicit extend and truncate.
- **Losing source locations.** Give each instruction one from the beginning, including those that passes create.

## Verify

- Parse then print is the identity over all test files, and the verifier rejects one hand-written example for each rule.
- An interpreter for the IR runs the test suite. Comparing its results before and after a pass finds miscompilations without a backend.
- Generate random control flow with loops and swaps, build SSA, leave it again, and compare the results with direct interpretation.
- Dump IR size after each lowering step for a known program; redundant parameters above a few percent point to an error in sealing.

## References

- [Braun et al., Simple and efficient construction of SSA form](https://pp.ipd.kit.edu/uploads/publikationen/braun13cc.pdf)
- [MLIR rationale: block arguments](https://mlir.llvm.org/docs/Rationale/Rationale/)
- [Cranelift IR reference](https://github.com/bytecodealliance/wasmtime/blob/main/cranelift/docs/ir.md)
