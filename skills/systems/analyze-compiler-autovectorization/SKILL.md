---
name: analyze-compiler-autovectorization
description: Find out why GCC or Clang did not vectorize a loop, or did it badly, from optimization remarks, and fix the source or flags. Use when a simple loop stays scalar, -O2 and -O3 differ a lot, a compiler upgrade slows a kernel, sums do not vectorize without fast-math, or remarks say cannot prove it is safe to reorder memory operations. For hand-written vectors see write-portable-simd-code.
license: MIT
metadata:
  subcategory: vectorization
  technologies: c, c++, gcc, clang, llvm
  stage: optimize
  level: senior
  environment: any
  tools: clang, gcc, compiler explorer, perf
  outputs: remark analysis, source or flag change, regression check
  related: write-portable-simd-code, optimize-cpp-cache-locality, benchmark-numerical-kernels-rigorously, prevent-c-undefined-behavior, implement-core-optimization-passes
  version: '1.0'
  provenance: original
---

# Analyze compiler autovectorization

End state: each hot loop is either vectorised at a known width with the reason recorded, or known to be impossible and handed to explicit SIMD, with a CI check that notices regressions.

## Workflow

1. Start from a profile, not from the list of all missed loops.
2. Ask the compiler:

   ```bash
   clang -O3 -march=x86-64-v3 -c k.c -Rpass=loop-vectorize -Rpass-missed=loop-vectorize -Rpass-analysis=loop-vectorize
   gcc -O3 -march=x86-64-v3 -c k.c -fopt-info-vec-optimized -fopt-info-vec-missed=vec.txt
   ```

   For Clang the *analysis* remark carries the reason; `missed` only says that it failed. With LTO the vectoriser runs at link time, so pass the flags to the linker step too.
3. Look up the reason below, change one thing, and compile again.
4. Check the machine code. "Vectorized" is not the same as "fast".
5. Measure with production trip counts. Runtime checks and remainders can make a vectorised loop slower for short arrays.

## Reasons and remedies

| Remark or cause | Remedy |
|---|---|
| Cannot prove safe to reorder memory operations; possible aliasing | `restrict` (`__restrict` in C++), or accept the runtime overlap check if only a few pointers are involved |
| Floating-point reduction needs reordering | Permit it for that code only: `#pragma clang fp reassociate(on)` as the first line of the enclosing block, `#pragma omp simd reduction(+:s)` with `-fopenmp-simd` (ignored without the flag), or `-fassociative-math -fno-signed-zeros -fno-trapping-math` per file |
| Could not determine number of iterations | Copy the bound to a local (`size_t n = v.size()`); a member or global might change through a store |
| `unsigned` 32-bit index with an offset | Wrap-around must be honoured. Use `size_t` or a signed type |
| Call in the loop | Inline it, or give the compiler a vector maths library: `-fveclib=libmvec -fno-math-errno` for Clang |
| `break` or early return on data | Split into blocks: test a whole block without a branch, then find the position |
| Store inside `if` | Make it unconditional: `a[i] = c ? x : a[i]`, if writing is allowed |
| Array of structs with a stride | Structure-of-arrays, or fewer fields |

## Things that surprise

- **GCC at `-O2`** vectorises only since GCC 12 and with the `very-cheap` cost model, which rejects loops that need a runtime check or a scalar remainder. Most loops with an unknown count therefore still need `-O3` or `-fvect-cost-model=dynamic`. Clang vectorises at `-O2`.
- **"Vectorized" float sums on AArch64 without fast-math**: Clang loads vectors but adds the lanes one by one in order, to keep the exact result. The remark claims width 4, the hot path is a chain of scalar `fadd s0, s0, ...`, and the speed-up is close to nothing. Look for `fadd.4s` or `fadd v0.4s`.
- **`-ffast-math` leaks**: linking with it can set flush-to-zero for the entire process, and before GCC 13 it did so from shared libraries as well. It also makes `isnan` checks disappear. Prefer the narrow flags.
- **Default x86-64 means SSE2.** Without `-march` or `target_clones` you never get AVX2.
- `#pragma clang loop vectorize(enable)` overrides cost, not legality. `#pragma omp simd` *asserts* safety, so wrong use gives wrong results.

## Pitfalls

- `restrict` is a promise. If the ranges overlap, you get silent corruption that no sanitizer reports.
- Benchmarks with constant sizes let the compiler specialise the loop. Pass sizes through an opaque function.
- `std::vector<bool>`, `volatile`, and atomics inside the loop prevent vectorisation.
- `char` output pointers alias everything, including the loop bound and your object's own members.

## Verify

- Disassemble the hot loop (`perf annotate`, or `objdump -d`) and confirm packed instructions of the expected width in the block that takes the samples.
- Results equal the scalar build, or lie within a justified tolerance for reassociated sums.
- Keep the check: compile the kernel in CI with `-Rpass-missed=loop-vectorize -Werror=pass-failed` alongside `vectorize(enable)`, or grep the `-fopt-info` output for the expected line.

## References

- [LLVM auto-vectorization](https://llvm.org/docs/Vectorizers.html)
- [GCC -fopt-info](https://gcc.gnu.org/onlinedocs/gcc/Developer-Options.html#index-fopt-info)
- [GCC -fvect-cost-model](https://gcc.gnu.org/onlinedocs/gcc/Optimize-Options.html#index-fvect-cost-model)
