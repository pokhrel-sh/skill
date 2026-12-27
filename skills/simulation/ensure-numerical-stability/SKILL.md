---
name: ensure-numerical-stability
description: Find where floating-point code loses digits, decide whether the problem or the algorithm is to blame, and rewrite the unstable step. Use when results change with compiler flags, thread count or float32, a variance comes out negative, NaN appears late in a run, small differences of large numbers matter, or a matrix is called nearly singular. Not for time-step limits of PDE schemes, see solve-pdes-with-finite-differences.
license: MIT
metadata:
  subcategory: numerics
  technologies: python, numpy, c++, fortran
  stage: debug
  level: senior
  environment: any
  tools: numpy, verificarlo, mpmath
  outputs: conditioning estimate, rewritten formulas, precision test
  related: solve-large-sparse-linear-systems, make-scientific-code-reproducible, choose-ode-solvers, benchmark-numerical-kernels-rigorously, write-property-based-tests
  version: '1.0'
  provenance: original
---

# Ensure numerical stability

End state: you know how many digits the answer can have, the code delivers close to that many, and a test fails if a refactor loses them.

## Workflow

1. **Measure before rewriting.** Run the calculation in `float32`, `float64` and, for a small case, 50 digits with `mpmath`. Digits lost between the last two are the algorithm's. If the result also swings when *inputs* change in the last digit, the problem itself is ill-conditioned and no rewrite helps.
2. **Estimate the conditioning.** For a linear system, expect to lose about `log10(cond(A))` digits. At a condition number of 1e10, `float64` leaves roughly 6 good digits and `float32` leaves none.
3. **Bisect to the first bad line.** Log the largest and smallest magnitudes per stage, and turn on traps: `np.seterr(all="raise", under="ignore")`, or `-ffpe-trap=invalid,zero,overflow` with gfortran.
4. **Replace the pattern:**

   | Unstable | Use |
   |---|---|
   | `log(1 + x)`, `exp(x) - 1` for small `x` | `log1p`, `expm1` |
   | `1 - cos(x)` near 0 | `2 * sin(x/2)**2` |
   | `(-b + sqrt(b*b - 4*a*c)) / (2*a)` with `b > 0` | `q = -(b + copysign(sqrt(disc), b)) / 2`, roots `q/a` and `c/q` |
   | `mean(x**2) - mean(x)**2` | Welford update, or subtract the mean first |
   | `log(sum(exp(v)))` | `logsumexp` |
   | `inv(A) @ b` | Factorise and solve |
   | Normal equations `A.T @ A` | QR or SVD; forming the product squares the condition number |
   | `acos(dot(a, b))` for small angles | `atan2(norm(cross(a, b)), dot(a, b))` |
   | Triangle area or predicates near degeneracy | Translate to a local origin; adaptive exact predicates |

5. **Rescale units** so state variables are near 1, then recheck. This alone repairs many "singular" Jacobians.
6. **Lock it in** with a test at the hard inputs and an error bound in units of the condition number.

## Pitfalls

- **Clock accumulation in `float32`.** Adding 0.001 a million times yields 991.14, not 1000. Near `t = 16384` adding 0.0009 changes nothing. Count steps in an integer and multiply.
- **NumPy sums are accurate only along the contiguous axis.** Pairwise summation is used there; summing `float32` values of 0.1 over the long axis of a `(10_000_000, 2)` array returns 1.0879e6 instead of 1.0e6. Pass `dtype=np.float64`.
- **`-ffast-math` deletes compensation.** Kahan's correction term is algebraically zero, so the compiler removes it, and `isnan` checks may be folded to false. Compile compensated kernels separately.
- **A tiny determinant does not mean singular.** `0.1 * eye(100)` has determinant 1e-100 and condition number 1. Use the condition number or the smallest singular value.
- **Hiding NaN with `nan_to_num` or an epsilon in the denominator** moves the failure downstream. Find the limit of the expression and code that branch.
- **Fused multiply-add** makes `a*b - c*d` asymmetric, so an exactly symmetric computation may differ by the last bit and give a slightly negative discriminant.

## Verify

- Shift test: `var(x + 1e8)` equals `var(x)` to the digits the shifted data can hold, and is never negative.
- Hilbert matrix of order 12 with a known solution: the relative *residual* stays near 1e-16 while the relative error is large. That pattern signals a stable solver on a bad problem.
- Roots of `x² + 1e8 x + 1` come out near -1e-8 and -1e8, with product 1.
- Perturb inputs in their last bit across 100 runs, or run under Verificarlo with random rounding. Digits shared by all runs are the ones to print.

## References

- [Goldberg, What every computer scientist should know about floating-point](https://docs.oracle.com/cd/E19957-01/806-3568/ncg_goldberg.html)
- [NumPy sum and pairwise summation](https://numpy.org/doc/stable/reference/generated/numpy.sum.html)
- [Verificarlo](https://github.com/verificarlo/verificarlo)
