---
name: design-bytecode-virtual-machine
description: Design the instruction set, frame layout, verifier and metadata of a bytecode VM so it stays fast, debuggable and extensible. Use when moving a tree-walking interpreter to bytecode, choosing stack versus register machine, encoding operands and jumps, or when deep recursion in the guest program overflows the host C stack. Not for speeding up an existing loop; see optimize-interpreter-dispatch.
license: MIT
metadata:
  subcategory: runtime
  technologies: c, c++, rust
  stage: design
  level: senior
  environment: any
  tools: disassembler
  outputs: instruction set specification, frame layout, bytecode verifier, disassembler
  related: optimize-interpreter-dispatch, build-baseline-jit-compiler, implement-tracing-garbage-collector, design-ast-and-visitors
  version: '1.0'
  provenance: original
---

# Design a bytecode virtual machine

End state: a written instruction set with exact stack or register effects, a verifier that enforces them, and frames laid out so that exceptions, GC and a later JIT do not force a redesign.

## Decisions

| Choice | Take it when | Cost |
|---|---|---|
| Stack machine | Small compiler, compact code, quick to ship | More instructions executed, extra pushes and copies |
| Register machine | Dispatch dominates the profile, or locals are reused heavily | Compiler needs register assignment; wider instructions |
| Fixed 32-bit instructions | Register design; cheap decode | Operand limits (for example 256 registers) need an escape |
| Byte-oriented encoding | Stack design, size matters | Cannot be decoded backwards; unaligned operands |
| Guest frames on a heap-allocated stack | You want coroutines, tail calls, deep recursion or stack traces | Native callbacks re-enter the loop and need a boundary frame |

## Workflow

1. **Specify each opcode as a contract**: operands, stack delta, values read and written, whether it can throw, allocate or call back into guest code. The last three decide where the program counter must be saved and where GC may run.
2. **Plan operand overflow on day one.** Provide a wide prefix or `_LONG` variants and test with a function holding more than 256 constants and a jump beyond the short range. Compilers usually fail here by truncating silently.
3. **Keep side tables outside the instruction stream**: line numbers, exception ranges, local names. Table-driven handlers cost nothing on the path that does not throw.
4. **Emit line entries per instruction range with columns**, because a call chain on one source line otherwise yields useless traces.
5. **Place safepoints at loop back-edges and calls.** Interrupts, GC, time slicing and hotness counters all share that poll.
6. **Reserve inline cache space next to instructions that look up names or types**, even if unused. CPython 3.11 took this route with `CACHE` entries; retrofitting changes every jump offset.
7. **Write the disassembler and verifier before the second compiler feature.**

## What the verifier checks

- Jump targets land on instruction starts, inside the function.
- Every path into a join has the same stack depth, and compatible types if the VM is typed.
- Local, constant and upvalue indexes are in range.
- No path falls off the end of the code.

## Pitfalls

- **Persisted bytecode becomes an API.** Store a format version and a hash of the opcode table, and regenerate from source on mismatch.
- **Unverified bytecode is native code execution** if the interpreter trusts indexes. Loading from disk or network needs the verifier always on, not only in debug builds.
- **Caching the stack pointer in a C local** gives a real speedup and a classic bug: a callee that reallocates the stack leaves the caller writing to freed memory. Reload after every call that may grow it.
- **Closures over loop variables** need an explicit close-upvalue instruction at scope exit, including on `break` and on throw.
- **Too many specialised opcodes early** exhaust the 8-bit space before profiling shows which ones matter.

## Verify

- Round-trip: disassemble, reassemble, compare bytes for the whole test corpus.
- Run the old tree walker and the VM on the same programs and compare output, error text and line numbers.
- Mutate random bytes in valid bytecode; the verifier must reject or the VM must run without a sanitizer report.
- Recurse one million guest calls. The result is a guest-level stack overflow error, never a host crash.

## References

- [The Implementation of Lua 5.0](https://www.lua.org/doc/jucs05.pdf)
- [JVM specification: verification of class files](https://docs.oracle.com/javase/specs/jvms/se21/html/jvms-4.html#jvms-4.10)
- [CPython `dis` module and instruction set](https://docs.python.org/3/library/dis.html)
