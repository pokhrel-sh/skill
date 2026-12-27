---
name: implement-fixed-point-dsp
description: Port floating-point signal processing to Q-format integers with planned headroom, rounding and saturation, checked bit by bit against a model. Use when a filter on a microcontroller or FPGA overflows, produces a DC offset, buzzes at silence, or sounds different from the float prototype. Not for choosing the filter itself; see design-digital-filters.
license: MIT
metadata:
  subcategory: signal-processing
  technologies: c, dsp, cmsis-dsp, fpga
  stage: implement
  level: senior
  environment: microcontroller, dsp or fpga
  tools: c compiler, python
  outputs: q-format table, fixed-point kernel, bit-exact test vectors
  related: design-digital-filters, analyze-spectra-with-fft, fit-firmware-in-constrained-memory, write-synthesizable-verilog
  version: '1.0'
  provenance: original
---

# Implement fixed-point DSP

End state: an integer implementation with a Q-format recorded for every node, a measured signal-to-noise ratio against the float reference, and defined behaviour at full scale.

## Workflow

1. **Check that you need it.** A Cortex-M4F or M33 with an FPU runs single-precision multiply-accumulate about as fast as integer. Fixed point pays on cores without an FPU, on FPGAs, and for wide SIMD.
2. **Measure ranges in the float model** at every node with worst-case input, not typical recordings. For a filter, the peak bound is the sum of absolute impulse-response values, which can exceed the peak of the frequency response.
3. **Write a Q-format table**: node, format, maximum, headroom. In Q15 the range is -1 to 0.99997, so a coefficient of 1.0 is not representable.
4. **Accumulate wide, then round once.** Q15 x Q15 gives Q30. Sum N products in an accumulator with log2(N) guard bits, add half an LSB, shift and saturate at the end.

   ```c
   static inline int16_t round_sat_q15(int64_t acc_q30) {
       int64_t v = (acc_q30 + (1 << 14)) >> 15;
       if (v > INT16_MAX) return INT16_MAX;
       if (v < INT16_MIN) return INT16_MIN;
       return (int16_t)v;
   }
   ```

5. **Handle biquad coefficients.** `a1` reaches magnitude 2, so store it in Q14 or use a post-shift, as CMSIS-DSP does with `postShift`. Note that CMSIS stores the feedback coefficients with the opposite sign from SciPy.
6. **Choose the structure**: direct form I with a wide accumulator for fixed point. Its state holds actual inputs and outputs, which are already bounded; the direct form II state can overflow internally while input and output look fine.
7. **Order the sections** with poles of low Q first and pair each pole pair with its nearest zeros.

## Pitfalls

- **Truncation is a bias, not merely noise.** An arithmetic shift rounds towards minus infinity and adds -0.5 LSB on average, which an integrator turns into a drift.
- **Wrap-around is what makes pops.** Saturate on the final output. Intermediate two's-complement wraps are harmless in a FIR if the final sum fits, so saturating each step can be worse.
- -32768 x -32768 is the only Q15 product that overflows Q31 after doubling. Test it explicitly.
- Limit cycles: a recursive filter with silent input may buzz at a constant small amplitude, since rounding keeps the feedback alive. Use a wider state, or error feedback from the discarded bits.
- Low cutoffs relative to the sample rate need more coefficient bits, because poles crowd near z=1. Q15 coefficients often fail for audio high-pass filters under about 100 Hz; use 32-bit coefficients.
- `int16_t` multiplication promotes to `int`, but `int32_t * int32_t` stays 32-bit and overflows. Cast one operand to `int64_t` first.
- Right shift of a negative signed value is implementation-defined in C, and left shift of one is undefined before C23.

## Verify

- Generate test vectors from a bit-accurate Python model that uses integers, and require exact equality on the target.
- Compute the signal-to-quantisation-noise ratio versus the float version at full scale and at -40 dBFS.
- Inputs that must behave: full-scale square wave, alternating maximum and minimum, impulse, 10 seconds of zeros after a loud signal.
- Rebuild with undefined-behaviour sanitising on the host; no shift or overflow report appears.

## References

- [CMSIS-DSP documentation](https://arm-software.github.io/CMSIS-DSP/latest/)
- [CMSIS-DSP biquad cascade, direct form I](https://arm-software.github.io/CMSIS-DSP/latest/group__BiquadCascadeDF1.html)
- [Julius O. Smith, Introduction to Digital Filters](https://ccrma.stanford.edu/~jos/filters/)
