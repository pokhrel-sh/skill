---
name: simulate-fluids-with-sph-or-grid
description: Choose between particle, grid and hybrid fluid solvers, implement the pressure step correctly, and test against decaying vortices and hydrostatic columns. Use when SPH water compresses, boils or explodes, smoke vanishes or looks syrupy, liquid volume shrinks in a level-set or FLIP solver, or the pressure solve fails to remove divergence. Not for engineering CFD cases, see run-openfoam-cfd-cases.
license: MIT
metadata:
  subcategory: physics
  technologies: c++, python, gpu, any
  stage: implement
  level: senior
  environment: any
  tools: none
  outputs: fluid solver, stability limits, vortex-decay and hydrostatic tests
  related: run-openfoam-cfd-cases, solve-pdes-with-finite-differences, solve-large-sparse-linear-systems, simulate-soft-bodies-and-cloth
  version: '1.0'
  provenance: original
---

# Simulate fluids with SPH or a grid

End state: a method chosen for the phenomenon, a step limited by the correct speeds, and measured viscosity and volume that match what was asked for.

## Decisions

| Situation | Method | Main weakness |
|---|---|---|
| Splashes, free surface, moving geometry | SPH with a pressure solve (DFSPH, IISPH) | Neighbour search cost, noisy pressure |
| Quick prototype, small tank | Weakly compressible SPH | Tiny step set by artificial sound speed |
| Smoke, gas, closed domain | Staggered (MAC) grid with projection | Numerical diffusion |
| Liquid with a detailed surface at scale | FLIP or APIC hybrid | Particle noise, volume drift |
| Drag, lift, wall shear numbers | None of these; a finite-volume CFD code | |

## Workflow

### Particles (SPH)

1. Set particle mass as `rho0 * spacing**3` and check the interior density sum is within about 1% of `rho0` *before* stepping.
2. In the weakly compressible form, choose sound speed `c >= 10 * v_max`, which holds density variation near 1%. Estimate `v_max` as `sqrt(2*g*H)` for a column of height `H`.
3. Take the smallest of three limits: about `0.25 * h / (c + v)`, `0.25 * sqrt(h / |a|)`, and `0.125 * h**2 / nu`.
4. Use the symmetric pressure force `p_i/rho_i² + p_j/rho_j²`. The naive average of pressures does not conserve momentum.
5. Represent walls with several layers of boundary particles, or a boundary-volume correction. A single sparse layer leaks.

### Grid

1. Store velocities on faces and pressure at centres. Collocated storage with centred differences allows a checkerboard pressure that the solve cannot see.
2. Advect, add forces, solve the pressure Poisson equation, subtract the gradient. The discrete gradient and divergence must be the negative transposes of each other, or divergence remains no matter how tightly the solve converges.
3. Enforce solid-wall velocities before computing divergence. In a closed box the right-hand side must sum to zero, or the system has no solution.

## Pitfalls

- **Particles clump or form strings** when pressure goes negative near a surface, where the density sum is deficient. Clamp negative pressure for free-surface flow.
- **Raising stiffness to stop compression** lowers the allowed step at the same time. If the step is not reduced, the result is the explosion.
- **Semi-Lagrangian advection is stable at any step but diffusive.** Smoke set to zero viscosity behaves like syrup. MacCormack, FLIP or a finer grid restores detail; vorticity confinement only imitates it.
- **Reporting the input viscosity as the fluid's.** The artificial viscosity term in SPH adds an effective value proportional to `h * c`, often far above the physical one.
- **Volume loss** in level sets is worst in thin sheets. Track total volume and correct with particles or a small divergence source.
- **Looks right at one resolution.** Doubling resolution changes the splash; decide which statistic must converge.

## Verify

- **Hydrostatic column**: starting at rest it must stay at rest, with pressure `rho*g*depth`. Kinetic energy that never decays shows a pressure or boundary defect.
- **Taylor-Green vortex** in a periodic box with `u = sin(kx)cos(ky)`: velocity decays as `exp(-2*nu*k²*t)`, kinetic energy as `exp(-4*nu*k²*t)`. Fit the decay to obtain the viscosity you really have, including with `nu = 0`.
- **Plane Poiseuille flow**: parabolic profile with peak `G*h²/(8*nu)` for body force `G` per unit mass and gap `h`.
- After projection the maximum of `|div u| * dt` is at the solver tolerance.
- Total momentum without walls or gravity is constant to rounding in symmetric SPH.
- **Lid-driven cavity** centreline velocities against the published tables for Reynolds number 100 and 1000.

## References

- [SPH techniques for physics-based simulation (tutorial)](https://arxiv.org/abs/2009.06944)
- [SPH tutorial site](https://sph-tutorial.physics-simulation.org/)
- [Ghia, Ghia and Shin cavity benchmark](https://doi.org/10.1016/0021-9991(82)90058-4)
