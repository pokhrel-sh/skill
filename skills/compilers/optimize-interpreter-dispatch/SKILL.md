---
name: optimize-interpreter-dispatch
description: Speed up a bytecode interpreter loop by measuring dispatch, spills and branch prediction, then applying threading, tail calls, superinstructions or quickening. Use when most time sits in one giant switch function, when computed goto gave no gain, or when a compiler upgrade made the VM slower. Not for designing the instruction set; see design-bytecode-virtual-machine.
license: MIT
metadata:
  subcategory: runtime
  technologies: c, c++, clang, gcc
  stage: optimize
  level: senior
  environment: linux
  tools: perf, objdump
  outputs: dispatch profile, optimised loop, before and after counters
  related: design-bytecode-virtual-machine, build-baseline-jit-compiler, interpret-hardware-performance-counters, design-trustworthy-benchmarks
  version: '1.0'
  provenance: original
---

# Optimize interpreter dispatch

End state: a measured drop in cycles per bytecode on real programs, with evidence that the generated code has the shape you intended.

## Baseline

Record these on three or more representative guest programs, not on an empty loop:

```bash
perf stat -r 10 -e cycles,instructions,branches,branch-misses,L1-icache-load-misses ./vm bench.bc
objdump -d ./vm | grep -cE 'jmp +\*'
```

Have the VM count executed bytecodes, and derive **cycles, instructions and branch misses per bytecode**. Those three numbers choose the technique:

| Reading | Likely cause | Try |
|---|---|---|
| Below about 0.1 misses per bytecode and many instructions | Handlers do too much work, or spill | Tail-call handlers, outlined slow paths, type specialisation |
| High misses per bytecode | Prediction of the shared indirect jump | Replicated dispatch, superinstructions |
| High icache misses | Handlers inlined too aggressively | Mark rare paths cold and `noinline` |
| Time is in helpers such as hash lookup | Dispatch is not the problem | Inline caches, object layout |

## Workflow

1. **Check that threading survived compilation.** The `objdump` count should be near the number of opcodes. A count of one or two means the compiler merged your `goto *table[op]` jumps back together. LLVM 19 did this to large interpreters, and it made CPython's older loop look slower than it was in comparisons.
2. **Separate the slow paths.** A single call to a big helper inside a handler forces callee-saved spills across the function. Move it to a `cold`, `noinline` function reached by tail call.
3. **Keep VM state in registers**: program counter, stack top and frame base as locals or handler parameters. Check the assembly of the `ADD` handler; loads of these from memory on each bytecode are the signal of failure.
4. **Consider one function per opcode** with `[[clang::musttail]]` and a calling convention such as `preserve_none` (Clang 19 or later). Without the second attribute the prologue saves often cancel the gain.
5. **Quicken**: rewrite an instruction in place to a type-specialised form after a few executions, with a guard that reverts it.
6. **Add superinstructions from dynamic pair counts**, not from intuition. Stop when a new one covers under roughly 1% of executed pairs.
7. **Apply PGO last**, and compare only PGO builds with PGO builds.

## Pitfalls

- **Folklore about threaded code is dated.** Indirect predictors since about Haswell use global history, so a plain switch may already predict well. The gain has to be shown on your hardware.
- **GCC may undo computed goto** through common subexpression elimination; its manual suggests trying `-fno-gcse` for such programs.
- **Superinstructions break debuggers and jump targets.** A branch into the middle of a fused pair needs the unfused form kept.
- **Quickened code is mutable.** Sharing it across threads needs atomic writes and guards that tolerate a stale opcode.
- **Code layout noise of a few percent** is common in a function this large. Repeat with a shuffled handler order before believing a 2% win.

## Verify

- Report the per-bytecode counters before and after on every benchmark, and include the ones that regressed.
- Run the full language test suite with specialisation forced on at the first execution, and once with it disabled.
- Repeat the `objdump` check in CI for the release compiler, so a toolchain upgrade cannot silently undo the work.

## References

- [LLVM issue: computed goto tail duplication regression](https://github.com/llvm/llvm-project/issues/106846)
- [What's new in Python 3.14: tail-call interpreter](https://docs.python.org/3/whatsnew/3.14.html)
- [Clang attribute reference: musttail and preserve_none](https://clang.llvm.org/docs/AttributeReference.html)
- [GCC optimisation options](https://gcc.gnu.org/onlinedocs/gcc/Optimize-Options.html)
