---
name: use-mixed-precision-safely
description: Move parts of a scientific code to single or half precision while keeping double-precision accuracy where it matters, using refinement, error checks and tooling. Use when a solver is bandwidth-bound in double, when a float version stagnates, drifts or never converges, or when a float port shows no speedup. Not for neural network training; see train-with-mixed-precision.
license: MIT
metadata:
  subcategory: measurement
  technologies: c++, fortran, lapack, cuda
  stage: optimize
  level: senior
  environment: any
  tools: compiler warnings, verificarlo
  outputs: precision map, error measurements, fallback path, before and after timings
  related: train-with-mixed-precision, benchmark-numerical-kernels-rigorously, solve-large-sparse-linear-systems, apply-roofline-model
  version: '1.0'
  provenance: original
---

# Use mixed precision safely

End state: each variable class has a justified precision, the final error is measured against a double reference, and a check at run time triggers a fallback.

## Baseline

Record runtime per phase and the *scientific* error of the double version against an analytic or finer solution. If discretisation error is 1e-4, storing fields to 1e-16 buys nothing. If the output is a small difference of large numbers, single precision may be hopeless. This comparison decides whether to continue.

| Format | Unit roundoff | Largest value |
|---|---|---|
| double | 1.1e-16 | 1.8e308 |
| single | 6.0e-8 | 3.4e38 |
| half (IEEE) | 4.9e-4 | 65,504 |
| bfloat16 | 3.9e-3 | 3.4e38 |

## Workflow

1. **Demote storage before arithmetic.** On bandwidth-bound code, the gain comes from moving fewer bytes. Large coefficient arrays, preconditioners and lookup tables are the best first candidates.
2. **Keep these in double**: global sums and dot products, residuals, time and coordinates, anything accumulated over many steps. Beyond 2^24, adding 1 to a float changes nothing.
3. **Use iterative refinement for linear systems.** Factorise in low precision, compute the residual `b - Ax` in double, solve for the correction, repeat. It converges when condition number × low-precision roundoff is clearly below 1, so for single precision that is about 1e7 at most.
4. **Convert one phase at a time**, and measure error and time after each.
5. **Add a run-time check** (residual norm, conserved quantity, or NaN count), with an automatic rerun of the step in double.

LAPACK's `dsgesv` implements this scheme with a fallback. A negative `ITER` means that it returned to double, so you paid for both. Log it, or you may ship a slower solver without noticing.

## Why the float version is not faster

- A literal such as `0.5` is a double in C and C++, so `x * 0.5` promotes the whole expression. Compile with `-Wdouble-promotion` (GCC and Clang) and write `0.5f`.
- `sqrt` from C headers takes a double; use `sqrtf` or `std::sqrt`.
- Conversions inside the inner loop halve the vector width. Convert whole blocks at the boundary.
- The loop was limited by latency or integer work, and precision was never the cost.

## Pitfalls

- **Tolerances written for double.** A relative tolerance of 1e-10 cannot be met by a float iterate, so the loop runs to its limit. Scale tolerances to the working precision, and stop on stagnation.
- **`-ffast-math` removes compensated summation**, because the compiler simplifies the correction term to zero. Exclude those files.
- **Half precision overflows quickly.** Squaring 256 already exceeds the range. Rescale the equations before using it.
- **MPI and file types.** A buffer changed to float but sent as `MPI_DOUBLE` reads past its end. Derive the MPI and HDF5 types from the C++ type in one place.
- **Subnormals** appear far earlier in single precision and may be slow on CPUs or flushed to zero on GPUs, which gives platform differences.
- **"It looks right"** after 100 steps says little about 100,000. Rounding drift needs the full run length.

## Verify

- Plot the error against the double reference over the full simulated time, for the most ill-conditioned case you support.
- Perturb the rounding with a tool such as Verificarlo. Digits that change between samples were never significant.
- Compare conserved quantities with the double run and with the discretisation error; the added error should stay at least ten times smaller than the latter.
- Report time to a *given accuracy*, including extra iterations and fallbacks. Cost per iteration alone flatters low precision.

## References

- [A Survey of Numerical Methods Utilizing Mixed Precision Arithmetic](https://arxiv.org/abs/2007.06674)
- [LAPACK dsgesv source and documentation](https://netlib.org/lapack/double/dsgesv.f)
- [What Every Computer Scientist Should Know About Floating-Point Arithmetic](https://docs.oracle.com/cd/E19957-01/806-3568/ncg_goldberg.html)
- [Verificarlo](https://github.com/verificarlo/verificarlo)
