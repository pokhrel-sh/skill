---
name: generate-code-with-llvm
description: Lower a language front end to LLVM IR that is correct, optimises well and links with C, using IRBuilder, the target machine and ORC JIT. Use when the verifier rejects generated IR, -O2 output is wrong but -O0 works, calls to C functions with structs crash, or the JIT reports "Symbols not found". Not for custom passes; see write-llvm-passes, or for fast compile times; see generate-code-with-cranelift.
license: MIT
metadata:
  subcategory: backend
  technologies: llvm, c++, rust, c
  stage: implement
  level: senior
  environment: any
  tools: opt, llc, lli, clang
  outputs: ir generator, object emission or jit, abi lowering, ir tests
  related: write-llvm-passes, generate-code-with-cranelift, design-ssa-intermediate-representation, bind-native-libraries-with-ffi, implement-instruction-selection
  version: '1.0'
  provenance: original
---

# Generate code with LLVM

End state: modules that pass the verifier, behave the same at each optimisation level, and follow the platform ABI at every boundary with C.

## Workflow

1. **Set the data layout and triple before creating any IR**, both from the `TargetMachine`. Without them target-specific optimisation is off and sizes are computed for a default machine. `setTargetTriple` takes a `Triple` since LLVM 21, and a string before.
2. **Keep mutable variables in `alloca`, in the entry block**, and let SROA and mem2reg build SSA. An `alloca` emitted inside a loop is not promoted and grows the stack on each iteration.
3. **Copy Clang.** For any construct with a C equivalent run `clang -O1 -Xclang -disable-llvm-passes -S -emit-llvm -o - file.c` with the same version, and compare the attributes as well as the instructions.
4. **Implement the C ABI yourself.** LLVM does not lower C structs. The front end must split or coerce small structs into registers, use `byval` and `sret` pointers for large ones, and mark 8- and 16-bit arguments `signext` or `zeroext`. Missing extension attributes produce garbage in the upper bits on some targets only.
5. **Verify each function** with `verifyFunction` as you finish it, and the module before optimisation. Release builds of LLVM do not assert, so develop against an assertions-enabled build.
6. **Run the standard pipeline** with `PassBuilder::buildPerModuleDefaultPipeline`, then emit an object through the target machine.
7. **For a JIT** use `LLJIT`. Add `DynamicLibrarySearchGenerator::GetForCurrentProcess` with the global prefix, or host functions fail with `Symbols not found`; on macOS that prefix is an underscore.

## Decisions

- **Overflow flags**: add `nsw` or `nuw` only if your language makes overflow undefined. With wrapping semantics leave them out; for checked arithmetic use `llvm.sadd.with.overflow`.
- **Facts worth emitting**: `inbounds` on element addresses, `noundef`, `nonnull`, `dereferenceable(N)`, `noalias` on unique parameters, range metadata for enum tags. Each is a promise: one false claim allows a miscompile far from its origin.
- **Linkage**: `internal` or `private` for anything not exported. This single choice enables most interprocedural work.
- **Aggregates**: load and store single fields. First-class struct values optimise poorly outside returns.

## Pitfalls

- **Mismatched calling conventions** between a `fastcc` function and its call site are undefined; the optimiser replaces the call with `unreachable`, and your program falls into the next function.
- **Booleans in memory**: store as `i8`, truncate to `i1` after loading.
- **`undef` is not "some fixed value".** Emit `poison` for placeholders and `freeze` where a single value is needed.
- **Out-of-range shifts and `fptosi`** give poison. Mask the amount or use `llvm.fptosi.sat` if the language defines the result.
- **Infinite loops** remain only if the function lacks `mustprogress`. Do not copy that attribute from C++ output.
- **`nocapture` is spelled `captures(none)`** since LLVM 21, and float literals print in a new form in 23. Tests that compare text break on each upgrade.

## Verify

- Run the language's test suite at `-O0`, `-O2` and with LTO, and compare outputs.
- Pass and return structs of 1 to 40 bytes with mixed int and float fields to C code compiled by Clang, in both directions, on each supported target.
- If only optimised code fails, use `-opt-bisect-limit=N` to find the pass, then look for a false promise in your input rather than an LLVM bug.
- A trivial getter compiles to the same assembly as its C counterpart.

## References

- [Performance tips for front-end authors](https://llvm.org/docs/Frontend/PerformanceTips.html)
- [LLVM language reference](https://llvm.org/docs/LangRef.html)
- [ORC design and implementation](https://llvm.org/docs/ORCv2.html)
