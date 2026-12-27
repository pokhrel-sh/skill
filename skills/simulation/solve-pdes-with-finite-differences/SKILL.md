---
name: solve-pdes-with-finite-differences
description: Discretise heat, wave, advection and reaction-diffusion equations on structured grids with a stable step, correct boundaries and a measured order of accuracy. Use when a finite-difference solution blows up in a checkerboard, a front smears or rings, Crank-Nicolson oscillates near sharp data, or the convergence rate is first order instead of second. Not for complex geometry, see solve-pdes-with-finite-elements.
license: MIT
metadata:
  subcategory: numerics
  technologies: python, numpy, fortran, c++
  stage: implement
  level: senior
  environment: any
  tools: numpy, scipy
  outputs: discretised solver, stability limit, observed-order table
  related: solve-pdes-with-finite-elements, solve-large-sparse-linear-systems, ensure-numerical-stability, write-mpi-domain-decomposition, verify-and-validate-simulations
  version: '1.0'
  provenance: original
---

# Solve PDEs with finite differences

End state: a scheme whose step satisfies a derived limit, whose boundaries keep the interior order, and whose error falls at the designed rate on a manufactured solution.

## Workflow

1. **Classify each term and give it its own treatment.** Diffusion wants implicit or small steps, advection wants upwind-biased or limited fluxes, stiff reactions want implicit pointwise solves. One method for all terms is limited by the worst.
2. **Compute the step limit in code** from the current fields, and log which term is binding:
   - Explicit diffusion: `dt <= dx**2 / (2 * d * D)` in `d` dimensions with equal spacing. Halving `dx` costs `2**(d+2)` times more work.
   - Explicit upwind advection: `sum(|u_i| * dt / dx_i) <= 1`.
   - Centred advection with forward Euler is unstable for *every* step without diffusion. Changing `dt` only delays it.
3. **Write in flux form** when the quantity is conserved: `u_new = u - dt/dx * (F[i+1/2] - F[i-1/2])`. Non-conservative forms of nonlinear laws converge to shocks that travel at the wrong speed.
4. **Treat boundaries to the interior's order.** A one-sided first-order derivative at a Neumann wall drags the whole diffusion solution towards first order. Use a ghost point set from the centred condition.
5. **Pick implicit diffusion by the data:** Crank-Nicolson for smooth data, backward Euler or a few backward Euler half-steps first (Rannacher start-up) for step initial data.
6. **Measure the order** on at least three grids before running the real case.

## Decisions for advection

| Need | Scheme | Price |
|---|---|---|
| Positivity, robustness | First-order upwind | Numerical diffusion about `u*dx*(1-C)/2` |
| Sharp fronts without wiggles | Finite-volume with a limiter, or WENO | More cost, first order at extrema for simple limiters |
| Smooth waves over long distance | High-order centred or compact, RK4 in time | Dispersion at the grid scale; needs filtering |

Centred differencing of advection-diffusion oscillates when the cell Peclet number `u*dx/D` exceeds 2, even when stable.

## Pitfalls

- **Crank-Nicolson is unconditionally stable but not damping.** At `D*dt/dx**2 = 10`, a step profile between 0 and 1 dips to about -0.07 after five steps, while backward Euler stays in range. Negative concentrations here are not an instability, and a slightly smaller step will not cure them.
- **Upwinding follows the local sign of velocity.** Hard-coding a direction works until the flow reverses.
- **Array axes.** `u[i, j]` with `x` on axis 1 and `dx != dy` gives plausible, wrong results on square grids. Test with unequal spacing and point counts.
- **Fixed `dt/dx**2` hides temporal error.** Refining both together reports order 2 in space even if time stepping is first order. Refine each separately.
- **Pure Neumann problems** are singular for steady states: the source must integrate to the boundary flux, and the solution is known only up to a constant.

## Verify

- Heat equation: `sin(pi*x)` on the unit interval decays as `exp(-pi**2 * D * t)`. The discrete mode must match its own amplification factor to rounding, a sharper test than the continuum one.
- Advect a bump one full period on a periodic domain and compare with the start: phase error and amplitude loss are then read separately.
- With zero-flux walls, total mass `sum(u) * dx` stays constant to rounding. Drift reveals a boundary-stencil bug.
- Observed order `log2(e_h / e_h2)` settles near the design value on three successive grids.
- Nonlinear codes: choose a solution, derive the source with a symbolic tool, and recover it at the design order.

## References

- [Rannacher start-up analysis, Giles and Carter](https://people.maths.ox.ac.uk/gilesm/files/giles_carter.pdf)
- [NASA tutorial on spatial grid convergence](https://www.grc.nasa.gov/www/wind/valid/tutorial/spatconv.html)
