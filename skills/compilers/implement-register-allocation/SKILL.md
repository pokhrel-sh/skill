---
name: implement-register-allocation
description: Implement or integrate a register allocator, from linear scan to SSA-based or graph colouring, with live ranges, constraints, spilling, moves and a checker. Use when generated code spills in hot loops, values are clobbered across calls, division or shift operands need fixed registers, or parallel moves lose a value. Not for choosing instructions; see implement-instruction-selection.
license: MIT
metadata:
  subcategory: backend
  technologies: any, rust, c++
  stage: implement
  level: staff
  environment: any
  tools: disassembler, fuzzer
  outputs: allocator, move resolver, allocation checker, spill statistics
  related: implement-instruction-selection, implement-dataflow-analysis, design-ssa-intermediate-representation, build-baseline-jit-compiler, generate-code-with-cranelift
  version: '1.0'
  provenance: original
---

# Implement register allocation

End state: every value is in the right place at every use, hot loops hold few spills, and an independent checker proves it for each compiled function.

## Decisions

| Situation | Approach |
|---|---|
| Baseline JIT, debug builds | One pass per block, spill everything at block ends |
| JIT with moderate quality | Linear scan over live intervals *with holes and splitting* |
| Ahead-of-time compiler | Priority-based with splitting and eviction, as LLVM's greedy allocator, or graph colouring with coalescing |
| Rust project | Use `regalloc2` before writing one |

On SSA form, interference graphs are chordal: register demand equals the maximum number of values live at once. That lets you spill first until pressure fits, then assign without failure. Fixed registers and calls weaken this guarantee.

## Workflow

1. **Compute liveness** with block arguments used on the edges. Number the instructions, leaving two points for each: "early" where inputs are read, "late" where outputs are written. An output may share a register with an input that dies there, unless it is marked early-clobber.
2. **Express constraints as data on each operand**: any register, a fixed register, same as input 0, stack allowed. Examples are `RAX:RDX` for x86 division, `CL` for shifts, two-address arithmetic, and argument registers.
3. **Model calls as clobbers** of the caller-saved set at the late point. Values live across a call then prefer callee-saved registers, whose save cost is paid once in the prologue.
4. **Choose spill candidates by weight**: uses multiplied by estimated block frequency (start with 10 per loop level), divided by the length of the range. Never spill the tiny ranges that spilling itself created, or the allocator does not terminate.
5. **Split before you spill**: around calls and at loop boundaries, so that a value sits in memory outside the loop and in a register inside.
6. **Rematerialise** constants and frame addresses instead of storing them.
7. **Resolve edges**: where a value's location differs between blocks, insert moves on the edge. Critical edges need their own block.
8. **Order parallel moves**: emit moves whose destination is not a pending source, and break the remaining cycles with a scratch register or an exchange. Keep a scratch path for memory-to-memory moves too.

## Pitfalls

- **Linear scan with whole intervals and no holes** treats a value as live through code where it is dead, and performs badly on functions with many branches.
- **Coalescing too eagerly** joins ranges into one that cannot be coloured. Coalesce conservatively, or be able to undo it by splitting.
- **Partial registers.** Writing `AL` retains the upper bits, writing `EAX` clears them. A spill slot reloaded with a different width reads garbage.
- **Garbage collection and unwinding** need to know where references are at safepoints. Record the location per value, and never keep only a derived interior pointer.
- **Spill slot reuse** needs its own interference check. Sharing by "the interval ended" ignores loops.
- **Quadratic behaviour** appears in generated code with tens of thousands of blocks. Put a limit on splitting and fall back to the simple allocator.

## Verify

- **Write a checker**: run a forward analysis over the *allocated* code that tracks which virtual value each location contains, and confirm each use against the original. It is small, independent of the algorithm, and catches almost everything; `regalloc2` ships one.
- Fuzz with random control flow and restrict the machine to three or four registers, which forces splits and cycles in every function.
- Count dynamic spills and reloads, weighted by execution, instead of static ones.
- Run the test suite with callee-saved registers poisoned at function entry and compared at exit.
- Look at the disassembly of the hottest loop before and after a heuristic change, and record compile time next to it.

## References

- [regalloc2](https://github.com/bytecodealliance/regalloc2)
- [SSA-based register allocation](https://compilers.cs.uni-saarland.de/projects/ssara/)
- [LLVM target-independent code generator: register allocation](https://llvm.org/docs/CodeGenerator.html#register-allocation)
