---
name: verify-and-validate-simulations
description: Produce evidence that a simulation solves its equations correctly and that those equations describe reality, with grid-convergence and validation-uncertainty numbers. Use when a reviewer asks for V&V, when the only check is that the plot looks right, when results shift on a finer mesh, when a refactor must not change physics, or when model error must be separated from numerical error. Not for estimating unknown inputs, see calibrate-simulation-parameters.
license: MIT
metadata:
  subcategory: rigor
  technologies: any
  stage: test
  level: senior
  environment: any
  tools: none
  outputs: verification report, convergence table with GCI, validation comparison, domain-of-validity statement
  related: calibrate-simulation-parameters, quantify-simulation-uncertainty, solve-pdes-with-finite-differences, solve-pdes-with-finite-elements, make-scientific-code-reproducible
  version: '1.0'
  provenance: original
---

# Verify and validate simulations

End state: three separate answers with evidence: is the code right, is this run resolved, and does the model match reality near where it will be used.

## Workflow

Do these in order. Validation of an unverified code can succeed through cancelling errors, and nobody will know.

1. **Code verification**: measure the order of accuracy against an exact solution. Order is the sharpest test available, since a bug that only makes answers slightly wrong still destroys it.
   - No exact solution? Manufacture one. Choose a smooth field with every term active and non-zero mixed derivatives, push it through the equations symbolically, and add the leftover as a source.
   - Exercise each boundary-condition type and each optional physics branch in its own case.
2. **Solution verification**: run the real problem on at least three grids with refinement ratio `r` of 1.3 or more. Compute the observed order and the grid convergence index:

   ```python
   import math

   def gci(fine, medium, coarse, r, safety=1.25):
       ratio = (coarse - medium) / (medium - fine)
       if ratio <= 1:
           raise ValueError(f"not in the asymptotic range, ratio={ratio:.3g}")
       p = math.log(ratio) / math.log(r)
       extrapolated = fine + (fine - medium) / (r**p - 1)
       return p, extrapolated, safety * abs((fine - medium) / fine) / (r**p - 1)

   print(gci(1.01, 1.04, 1.16, 2))
   ```

   That example gives order 2, an extrapolated value of 1.00 and an index of about 1.2%. Use a safety factor of 3 with only two grids.
3. **Validation**: compare against measurements *not* used for tuning. Let `E = simulation - data` and `u = sqrt(u_num² + u_input² + u_data²)`.

   | Outcome | Conclusion |
   |---|---|
   | `abs(E)` much larger than `u` | Model-form error, roughly equal to `E` |
   | `abs(E)` at or below `u` | Agreement within noise; the model error is hidden, not zero |

4. **Write the domain of validity**: the ranges and dimensionless groups covered by the data, and how far the intended use lies outside.
5. **Automate step 1 in CI**, with a pass band such as observed order within 0.2 of design.

## Pitfalls

- **Comparing with another code.** Two codes sharing a model or a paper agree on the same mistake. It counts as evidence of neither step.
- **Order measured on trivial solutions.** A linear or symmetric field lies inside many discretisations, making the error zero and hiding everything.
- **Iteration error masquerading as discretisation error.** Converge solvers at least two orders tighter than the difference between grids, or the observed order is noise.
- **Oscillatory convergence** (changes with alternating sign) invalidates the formula above. Report the spread instead of forcing a `p`.
- **Observed order far above design** is not a triumph. It normally signals that the coarse grid is outside the asymptotic range; cap `p` at the design value in the index.
- **Validating one scalar.** Drag can be right with the separation point wrong. Compare profiles and a second, independent quantity.
- **Golden-file regression tests freeze bugs.** They show that nothing changed, which is a different claim. Regenerate them only alongside a passing order test.
- **Shocks and singularities** cut the achievable order to about one or less. State the expected value for the case at hand before measuring.

## Verify

- Plant a bug: flip one sign in a boundary stencil. The order test must fail. If it passes, the manufactured solution does not exercise that code.
- Conservation audit on the real case: net flux, generation and storage of mass, momentum and energy close to solver tolerance.
- Limits and symmetries: zero forcing gives no motion, a mirrored set-up gives the mirrored answer, and doubling all lengths at fixed dimensionless groups changes nothing.
- A colleague reproduces the convergence table from the report alone.

## References

- [NASA: examining spatial grid convergence](https://www.grc.nasa.gov/www/wind/valid/tutorial/spatconv.html)
- [Sandia: code verification by manufactured solutions](https://www.osti.gov/biblio/759450)
- [ASME V&V 20](https://www.asme.org/codes-standards/find-codes-standards/standard-for-verification-and-validation-in-computational-fluid-dynamics-and-heat-transfer)
