---
name: write-portable-simd-code
description: Write explicit SIMD that runs well on SSE/AVX, AVX-512, NEON and SVE with runtime dispatch, safe tails and consistent results. Use when a hot kernel needs vectors the compiler will not produce, x86 intrinsics must be ported to ARM, a binary dies with SIGILL on older CPUs, or scalar and vector results differ. Try the compiler first; see analyze-compiler-autovectorization.
license: MIT
metadata:
  subcategory: vectorization
  technologies: c++, rust, simd, neon, avx
  stage: implement
  level: senior
  environment: any
  tools: highway, simde, perf, objdump
  outputs: vector kernel, scalar reference, cross-architecture tests
  related: analyze-compiler-autovectorization, optimize-cpp-cache-locality, benchmark-numerical-kernels-rigorously, interpret-hardware-performance-counters, harden-c-builds-with-compiler-flags
  version: '1.0'
  provenance: original
---

# Write portable SIMD code

End state: one source for the kernel, the best available instruction set chosen at run time, no out-of-bounds reads at the tail, and agreement with a scalar reference within a stated tolerance on every target.

## Decisions

| Situation | Approach |
|---|---|
| New kernels, several targets, C++ | Google Highway: vector-length agnostic, dispatch included |
| Existing SSE/AVX code that must run on ARM soon | SIMDe headers as a bridge, then rewrite only the hot kernels |
| Fixed-width small maths (vec4, matrices) | GCC/Clang vector extensions, or Highway's `FixedTag` |
| C++26 toolchain | `std::simd`; experimental in GCC 16, so check your other compilers |
| Rust stable | `std::arch` with `is_x86_feature_detected!`, or a crate such as `wide` or `pulp`. `std::simd` is nightly only |

Confirm first that the kernel is limited by computation. A loop waiting for DRAM gains nothing from wider vectors.

## Workflow

1. Keep a plain scalar version. It serves as reference, fallback and test oracle.
2. Write for an unknown lane count:

   ```cpp
   const hn::ScalableTag<float> d;
   const size_t N = hn::Lanes(d);
   const auto vk = hn::Set(d, k);
   size_t i = 0;
   for (; i + N <= n; i += N)
     hn::StoreU(hn::Mul(vk, hn::LoadU(d, x + i)), d, x + i);
   if (i < n)
     hn::StoreN(hn::Mul(vk, hn::LoadN(d, x + i, n - i)), d, x + i, n - i);
   ```

   Use `LoadN`/`StoreN` for the tail. `MaskedLoad` may still fault on masked-off lanes on NEON and pre-AVX-512 AMD.
3. Restructure data to structure-of-arrays, or use interleaved loads, before tuning instructions. Shuffles inside the loop often cost more than the arithmetic.
4. **Dispatch once per call of a large kernel**, not per element. Highway builds each target through `foreach_target.h`; by hand, use one source file per instruction set.
5. Unroll by the latency-throughput product for reductions. One accumulator for FMA uses a fraction of the hardware; start with 4 to 8 independent ones.
6. Check the disassembly for the intended instructions, and measure on every architecture you ship.

## Pitfalls

- **ODR and illegal instructions**: a file compiled with `-mavx2` that includes a header with inline functions (`std::vector`, `std::max`) emits AVX2 copies of them. The linker may keep that copy for the *whole program*, which then dies with `SIGILL` on old CPUs. Use per-function target attributes, or keep such files free of shared inline code.
- **`movemask` has no NEON equivalent.** Narrow with `vshrn_n_u16(..., 4)` to a 64-bit value with 4 bits per lane, and divide the bit index by 4.
- **Byte shuffles differ**: `pshufb` uses the low 4 bits of an index and zeroes the lane if bit 7 is set. NEON `tbl` returns zero for any index of 16 or more.
- **Min and max with NaN**: x86 `minps` returns the second operand; NEON `fmin` returns NaN.
- **Float to int overflow**: x86 yields 0x80000000, ARM saturates.
- **FMA** rounds once, so results differ in the last bits from multiply-then-add. Compilers may also fuse *scalar* code (`-ffp-contract`), so your reference changes between compilers.
- AVX2 shuffles work within 128-bit halves. A direct widening of SSE code permutes wrongly across the middle.
- SVE vector types have no compile-time size: no arrays, members or `sizeof`.

## Verify

- Property test against the scalar version for all lengths 0 to 4N+1 and all misalignments, with the buffer ending exactly at a guard page or under ASan.
- Include NaN, infinities, denormals, -0.0 and integer extremes, with the accepted differences written down.
- Force each target in CI: disable targets in Highway, emulate with `qemu-aarch64 -cpu max,sve512=on`, and use Intel SDE for AVX-512.
- Run the release binary on the oldest supported CPU model (`qemu-x86_64 -cpu Nehalem`).

## References

- [Highway quick reference](https://google.github.io/highway/en/master/quick_reference.html)
- [Intel intrinsics guide](https://www.intel.com/content/www/us/en/docs/intrinsics-guide/index.html)
- [SIMDe](https://github.com/simd-everywhere/simde)
- [Rust std::arch](https://doc.rust-lang.org/std/arch/index.html)
