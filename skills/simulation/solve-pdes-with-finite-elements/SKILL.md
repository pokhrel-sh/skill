---
name: solve-pdes-with-finite-elements
description: Solve PDEs with finite elements in FEniCSx, deal.II, MFEM or similar, choosing spaces that do not lock and proving convergence rates. Use when a beam model is far too stiff, pressure shows a checkerboard, a mixed formulation gives a singular matrix, a Neumann condition seems ignored, or DOLFINx LinearProblem complains about petsc_options_prefix. Not for structured-grid schemes, see solve-pdes-with-finite-differences.
license: MIT
metadata:
  subcategory: numerics
  technologies: python, fenicsx, c++, petsc
  stage: implement
  level: senior
  environment: any
  tools: dolfinx, gmsh, paraview
  outputs: weak form, element choice, convergence table, exported fields
  related: solve-large-sparse-linear-systems, solve-pdes-with-finite-differences, verify-and-validate-simulations, visualize-scientific-data, simulate-soft-bodies-and-cloth
  version: '1.0'
  provenance: original
---

# Solve PDEs with finite elements

End state: a weak form with every boundary condition accounted for, an element pair that is stable for the physics, and error norms that fall at the theoretical rate.

## Workflow

1. **Derive the weak form on paper and mark each boundary piece** as essential (built into the space) or natural (a surface integral). A boundary you forget gets zero flux, silently. That is the usual cause of "my Neumann condition is ignored".
2. **Choose the element by the constraint:**

   | Physics | Works | Fails, and how |
   |---|---|---|
   | Diffusion, compressible elasticity | Lagrange P1 or P2 | Linear triangles and tets are very stiff in bending |
   | Nearly incompressible solid (Poisson ratio near 0.5) | Mixed displacement-pressure, or P2 and higher with care | P1 locks: displacement collapses towards zero |
   | Stokes flow | Taylor-Hood P2/P1, MINI | Equal-order pairs give a pressure checkerboard unless stabilised |
   | Maxwell | Nedelec edge elements | Nodal elements produce spurious modes |
   | Darcy with local conservation | Raviart-Thomas with piecewise-constant pressure | Continuous pressure loses cellwise mass balance |

3. **Tag boundaries in the mesher** (Gmsh physical groups) instead of matching coordinates with tolerances, which select the wrong facets after refinement of curved geometry.
4. **Solve small with a direct solver first.** Once the discretisation is verified, change to an iterative solver. Debugging both at once wastes days.
5. **Compute errors in both the L2 and H1 norms** over a refinement sequence.

## DOLFINx notes

The interface changes between minor releases, so read the demos at the tag you installed. Recent versions require a `petsc_options_prefix` argument to `LinearProblem`:

```python
from dolfinx.fem.petsc import LinearProblem

def solve(a, L, bcs):
    options = {"ksp_type": "preonly", "pc_type": "lu", "ksp_error_if_not_converged": True}
    return LinearProblem(a, L, bcs=bcs, petsc_options_prefix="main_", petsc_options=options).solve()
```

Without `ksp_error_if_not_converged`, a failed Krylov solve returns a field that plots perfectly well. On more than one process, integrals from `assemble_scalar` are local to the rank and need an MPI sum.

## Pitfalls

- **The error norm that flatters itself.** Interpolating the exact solution into the *same* space and subtracting compares nodal values, where some elements are superconvergent. Interpolate into a space two or three degrees higher, or integrate the exact expression.
- **Straight-sided elements on curved boundaries** cap the achievable rate. With P2 or above, use a curved (isoparametric) mesh.
- **Re-entrant corners.** On an L-shaped domain the solution is singular, and uniform refinement gives a reduced rate whatever the polynomial degree. Grade the mesh; do not hunt for a bug.
- **Stress at a sharp corner or point load diverges** with refinement. Never quote that maximum as a design stress.
- **Automatic quadrature** on rational or exponential coefficients can choose a very high degree and make assembly the slowest step. Cap it in the measure's metadata and check the result does not move.

## Verify

- **Patch test**: impose a linear displacement on the boundary of an irregular mesh. The interior must reproduce it to solver tolerance with P1.
- **Manufactured solution**: for smooth data, degree `p` Lagrange gives L2 error of order `p + 1` and H1 error of order `p`.
- **Cantilever**: tip deflection approaches `F L³ / (3 E I)` for a slender beam under an end load. If it is far below and creeps upward with refinement, that is locking.
- Reactions balance: the sum of support forces equals the applied load, and boundary flux equals the integrated source.
- For Stokes, plane Poiseuille flow with Taylor-Hood is reproduced to rounding, since the exact solution lies in the space.

## References

- [DOLFINx Poisson demo](https://github.com/FEniCS/dolfinx/blob/main/python/demo/demo_poisson.py)
- [DefElement, element definitions](https://defelement.org/)
- [deal.II step-7, convergence tables](https://www.dealii.org/current/doxygen/deal.II/step_7.html)
