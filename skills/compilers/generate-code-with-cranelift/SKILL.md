---
name: generate-code-with-cranelift
description: Generate native code from Rust with Cranelift for a JIT or a fast debug backend, covering SSA building, block sealing, calls, traps and memory flags. Use when LLVM compile time is too high, FunctionBuilder panics that a block is not sealed or filled, a declared function is missing at finalize, or JIT code crashes on call. Not for peak optimisation; see generate-code-with-llvm.
license: MIT
metadata:
  subcategory: backend
  technologies: cranelift, rust, wasmtime
  stage: implement
  level: senior
  environment: any
  tools: cargo, clif-util
  outputs: codegen module, jit host, clif tests
  related: generate-code-with-llvm, build-baseline-jit-compiler, design-ssa-intermediate-representation, audit-rust-unsafe-code-with-miri, implement-register-allocation
  version: '1.0'
  provenance: original
---

# Generate code with Cranelift

End state: functions compiled in-process within milliseconds, checked by the verifier in tests, with a safe boundary around the one unsafe call.

The snippet was compiled and run with Cranelift 0.139. The API changes with nearly every monthly release, so pin all `cranelift-*` crates to one version and upgrade them together.

## Decisions

- **Cranelift**: JITs, plugins, debug builds, untrusted input as in Wasmtime. **LLVM**: long-running numeric code, vectorisation, exotic targets. Cranelift does no loop vectorisation and little inlining, so do high-level optimisation in your own IR.
- **`cranelift-jit` or `cranelift-object`**: both implement `Module`, so write the generator against the trait and support both.
- **`opt_level`**: the default is `none`. Set `speed` to enable the e-graph mid-end.

## Workflow

1. **Create the ISA from the host** with `cranelift_native::builder()`, and enable `enable_verifier` in tests.
2. **Build SSA through variables.** Declare a variable, then use `def_var` and `use_var`; the builder inserts block parameters. This is the loop shape:

   ```rust
   let (n, sum) = (b.declare_var(types::I64), b.declare_var(types::I64));
   let arg = b.block_params(entry)[0];
   b.def_var(n, arg);
   let zero = b.ins().iconst(types::I64, 0);
   b.def_var(sum, zero);
   b.ins().jump(head, &[]);

   b.switch_to_block(head); // not sealed: the back edge is still missing
   let nv = b.use_var(n);
   b.ins().brif(nv, body, &[], exit, &[]);

   b.switch_to_block(body);
   b.seal_block(body);
   let (s, nv) = (b.use_var(sum), b.use_var(n));
   let s = b.ins().iadd(s, nv);
   let nv = b.ins().iadd_imm_s(nv, -1);
   b.def_var(sum, s);
   b.def_var(n, nv);
   b.ins().jump(head, &[]);
   b.seal_block(head); // all predecessors are known now
   ```

3. **Seal each block as soon as its last predecessor exists.** `seal_all_blocks` at the end is a valid shortcut, but creates more block parameters than needed.
4. **Finish**: `b.finalize(module.target_config())` in 0.139 (older versions take no argument), `define_function`, `clear_context`, then `finalize_definitions` before asking for a pointer.
5. **Call host functions** by registering them with `JITBuilder::symbol`, declaring them with `Linkage::Import`, and `declare_func_in_func`. Signatures must use the host's calling convention.
6. **Reuse** `Context` and `FunctionBuilderContext` across functions; allocation is a considerable share of compile time for small ones.

## Pitfalls

- **`FunctionBuilder finalized, but block ... is not sealed`** nearly always refers to a loop header. The related "not filled" panic means that a block lacks its terminator.
- **`JITModule` does not free code when dropped.** Memory is released only by the unsafe `free_memory`, once no pointer into it remains. Long-lived services leak by default.
- **Integers have no sign**; instructions do. Choosing `udiv` for `sdiv`, or `uextend` for `sextend`, passes the verifier.
- **Division by zero and `INT_MIN / -1` trap** with a hardware signal. Without a signal handler that kills the process. Emit an explicit check, or handle traps as Wasmtime does.
- **`MemFlags::trusted()`** promises aligned and non-trapping access. Use the default flags for any address derived from user input.
- **Struct arguments** are not lowered for you. Pass pointers, or primitives, across the boundary.
- **Transmuting to the wrong signature** is undefined behaviour with no check. Generate the Rust type and the Cranelift signature from a single definition.

## Verify

- Print `ctx.func.display()` and compare it in snapshot tests; `ctx.set_disasm(true)` before compiling exposes the machine code.
- For random inputs, compare the JIT result with an interpreter of your language, edge values included.
- Run on both x86-64 and AArch64. Differences typically come from narrow integers whose upper bits were assumed to be zero.
- Compile and free 100,000 functions and check that resident memory is flat.

## References

- [cranelift-frontend API](https://docs.rs/cranelift-frontend/latest/cranelift_frontend/)
- [Minimal JIT example](https://github.com/bytecodealliance/wasmtime/blob/main/cranelift/jit/examples/jit-minimal.rs)
- [Cranelift IR](https://github.com/bytecodealliance/wasmtime/blob/main/cranelift/docs/ir.md)
