---
name: build-baseline-jit-compiler
description: Build a fast one-pass JIT that turns bytecode into machine code, with W^X memory, inline caches, deoptimisation and tooling support. Use when an interpreter is already tuned but too slow, when JIT code crashes only on ARM or Apple Silicon, when mprotect or MAP_JIT fails, or when perf shows unknown symbols for generated code.
license: MIT
metadata:
  subcategory: runtime
  technologies: x86-64, aarch64, c, c++, rust
  stage: implement
  level: staff
  environment: linux, macos
  tools: perf, gdb, objdump
  outputs: template compiler, code memory manager, differential tests
  related: design-bytecode-virtual-machine, optimize-interpreter-dispatch, implement-instruction-selection, generate-code-with-cranelift, implement-generational-gc
  version: '1.0'
  provenance: original
---

# Build a baseline JIT compiler

End state: hot functions run as native code produced in one linear pass, can fall back to the interpreter at any bytecode boundary, and are visible to profilers and debuggers.

## Workflow

1. **Share the interpreter's frame layout.** If locals and stack slots live at the same places, entering mid-loop, falling back and unwinding need no translation. It costs some loads and saves most of the project's risk.
2. **Emit a fixed template per opcode**, calling runtime helpers for anything complex. Removing dispatch and operand decoding is the first win; keep register allocation for a later tier.
3. **Record a map from bytecode offset to native offset** for exceptions, on-stack entry at loop headers and stack traces.
4. **Manage code memory as never writable and executable at once** (next section).
5. **Add inline caches** for property access and calls. They usually matter more than better arithmetic code.
6. **Count calls and loop back-edges**, and compile when the counter crosses a threshold that you tune by total run time on short programs as well as long ones.
7. **Register the code with tools** from the start; debugging anonymous addresses wastes days.

## Code memory rules

- *Linux*: map read-write, write, then `mprotect` to read-execute. For patching while other threads run, map the same pages twice, one view writable and one executable. SELinux policies may refuse an executable anonymous mapping, so test on an enforcing host.
- *Apple Silicon*: allocate with `mmap(..., MAP_JIT, ...)` and bracket writes with `pthread_jit_write_protect_np(0)` and `(1)`. The switch is per thread. Under the Hardened Runtime the app needs the `com.apple.security.cs.allow-jit` entitlement and gets a single `MAP_JIT` region, so reserve one large area and suballocate.
- *Any AArch64*: instruction and data caches are not coherent. Call `__builtin___clear_cache(start, end)` after writing and before executing. x86 hides the omission; ARM fails intermittently.

## Pitfalls

- **Stack alignment.** The System V x86-64 ABI wants `rsp` 16-byte aligned at a call. A violation surfaces as a crash inside libc on a `movaps`, far from the JIT.
- **Branch range.** A direct branch reaches ±2 GB on x86-64 and ±128 MB on AArch64. Helpers in shared libraries can lie outside it, so provide veneers or indirect calls.
- **Moving GC and embedded pointers.** Object addresses baked into code must be listed as roots and rewritten, with a cache flush, when objects move.
- **Freeing code that is still on some stack.** Invalidate entry points at once, and release memory only after all threads pass a safepoint outside it.
- **Integer semantics leak in from the machine**: shift counts, division edge cases and overflow must match the interpreter exactly.

## Verify

- Run each test three ways: interpreter only, JIT at first call, and JIT with forced fallback at every possible point. Outputs must match, including error messages.
- Generate random bytecode that passes your verifier and compare interpreter with JIT.
- Write `/tmp/perf-PID.map` lines as `START SIZE name`, in hex without `0x`, and confirm that `perf report` names your functions.
- Measure time to first result as well as peak throughput. A JIT that wins only after ten seconds loses on scripts.

## References

- [Apple: porting just-in-time compilers to Apple silicon](https://developer.apple.com/documentation/apple-silicon/porting-just-in-time-compilers-to-apple-silicon)
- [Linux perf JIT interface](https://github.com/torvalds/linux/blob/master/tools/perf/Documentation/jit-interface.txt)
- [GDB JIT compilation interface](https://sourceware.org/gdb/current/onlinedocs/gdb.html/JIT-Interface.html)
