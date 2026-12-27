---
name: implement-instruction-selection
description: Lower a compiler IR to target instructions by legalising, tiling and folding without changing semantics. Use when writing a backend's isel, when addressing modes or immediates are not being folded, when llc prints "Cannot select", or when a miscompile appears only after selection on x86-64 or AArch64. Not for assigning physical registers; see implement-register-allocation.
license: MIT
metadata:
  subcategory: backend
  technologies: llvm, x86-64, aarch64
  stage: implement
  level: senior
  environment: any
  tools: llc, objdump
  outputs: selection rules, legalisation table, per-pattern tests
  related: implement-register-allocation, design-ssa-intermediate-representation, generate-code-with-llvm, generate-code-with-cranelift, build-baseline-jit-compiler
  version: '1.0'
  provenance: original
---

# Implement instruction selection

End state: every legal IR operation has a fallback rule, profitable combinations fold into single instructions, and each rule is proven equivalent on edge-case operands.

## Workflow

1. **Legalise before selecting.** For each (operation, type) pair record legal, widen, narrow, split or libcall. Selection rules that also handle illegal types multiply until nobody can check them.
2. **Write one unfolded rule per legal operation first.** Coverage beats quality at this stage: a missing optimisation is slow, a missing rule is a crash.
3. **Walk each block bottom-up.** Uses are seen before definitions, so a root pattern can absorb its operands, and any value nobody requested is dead and is never emitted.
4. **Add folds by decreasing size** (maximal munch), each guarded by the conditions in the next section. Move to cost-based DAG covering only when you can show a benchmark where greedy picks badly.
5. **Leave register constraints as constraints.** Emit two-address, fixed-register (`idiv`, variable `shl` in `cl`) and clobber information as operand constraints. Do not pick registers here.
6. **Compare with a mature backend.** Compile the equivalent C with `clang -O2 -S` and look at what it folds that you do not.

## Decisions

| Fold | Legal only if |
|---|---|
| Load into an ALU operand | The load has one use, and no store, call or barrier lies between it and the consumer |
| Constant into an x86-64 operand | It survives sign extension from 32 bits; `0xFFFFFFFF` as a 64-bit value does not |
| Constant into AArch64 `add`/`sub` | 12 bits, optionally shifted left by 12 |
| Constant into AArch64 `and`/`orr`/`eor` | It is an encodable repeating bitmask; zero and all-ones are not |
| Zero-extend i32 to i64 | Free when a 32-bit instruction defined the value. A truncation does not guarantee clear upper bits |
| Compare into a branch | Nothing that writes flags is scheduled in between |

## Pitfalls

- **Zeroing a register with `xor r, r` writes EFLAGS.** Rematerialising a zero between a compare and its jump silently changes the branch. Use `mov r, 0` there.
- **Floating equality needs two checks on x86.** `ucomisd` reports unordered through the parity flag, so `a == b` must also reject PF=1, or NaN compares equal.
- **Division differs per target.** `INT_MIN / -1` and division by zero trap on x86; AArch64 returns a value for both. Decide the IR's meaning, then insert the checks the target lacks.
- **Scalar shift counts are masked by hardware, vector ones generally are not.** An IR that defines oversized shifts as zero needs explicit code for scalars.
- **Folding a multi-use load duplicates the access.** That is a performance bug for ordinary memory and a correctness bug for volatile or atomic memory.

## Verify

- One test per rule that checks the emitted instruction, plus an execution test over `0, 1, -1, MIN, MAX` and NaN where relevant.
- Turn all folds off with a flag and diff program output against the folded build. A difference isolates the fault to a fold.
- In LLVM, `llc -stop-after=finalize-isel` prints machine IR after SelectionDAG selection. With an assertions build, `-debug-only=isel` shows the matching trace.
- Count dynamic instructions before and after a fold on a real workload. Static code size alone can mislead.

## References

- [LLVM target-independent code generator](https://llvm.org/docs/CodeGenerator.html)
- [LLVM GlobalISel pipeline](https://llvm.org/docs/GlobalISel/Pipeline.html)
- [Cranelift ISLE language reference](https://github.com/bytecodealliance/wasmtime/blob/main/cranelift/isle/docs/language-reference.md)
