---
name: simulate-soft-bodies-and-cloth
description: Simulate cloth, ropes and deformable solids with XPBD, implicit springs or finite elements so stiffness is physical and contact does not tangle. Use when cloth gets stiffer with more solver iterations or a smaller timestep, stretches like rubber under its own weight, passes through itself or a character, or an explicit spring model explodes. Not for engineering stress results, see solve-pdes-with-finite-elements.
license: MIT
metadata:
  subcategory: physics
  technologies: c++, python, gpu, any
  stage: implement
  level: senior
  environment: any
  tools: none
  outputs: deformable solver, collision handling, sag and bending tests
  related: build-rigid-body-solver, solve-pdes-with-finite-elements, simulate-fluids-with-sph-or-grid, stabilize-game-physics, choose-ode-solvers
  version: '1.0'
  provenance: original
---

# Simulate soft bodies and cloth

End state: material behaviour set by physical parameters rather than by iteration count, tests that measure sag and bending, and contact that never starts a frame tangled.

## Decisions

| Need | Method | Know before choosing |
|---|---|---|
| Real-time, robust, art-directed | XPBD with substeps | Under-converged results look too soft |
| Few stiff springs, offline or medium scale | Implicit Euler on springs | One linear solve per step; numerical damping grows with the step |
| Volumetric flesh, rubber, measured materials | Corotational or neo-Hookean finite elements | Linear tetrahedra lock near incompressibility |
| Guaranteed intersection-free | Incremental potential contact | Far slower, but no untangling needed |
| Teaching or tiny systems | Explicit springs | Step must satisfy `h < 2 * sqrt(m / k)` for one spring, and less in a mesh |

## Workflow

1. **State parameters in physical units**: areal density in kg/m², stretch and bending stiffness, thickness. Compliance in XPBD is the inverse stiffness, in m/N for a distance constraint.
2. **Implement the compliant update**, resetting the multiplier each substep:

   ```cpp
   float alpha = compliance / (h * h);          // h is the SUBSTEP length
   float dlambda = (-C - alpha * lambda) / (wA + wB + alpha);
   lambda += dlambda;
   xA += wA * dlambda * n;
   xB -= wB * dlambda * n;                      // C = |xA - xB| - rest, n from B to A
   ```

3. **Spend the budget on substeps, not iterations.** Twenty substeps with one iteration each converge better than one step with twenty iterations, and add less damping.
4. **Detect collisions once per frame with a margin**, evaluate them each substep, and limit the speed so nothing travels more than half the thickness per substep.
5. **Separate stretch, shear and bending constraints**, so each can be tuned without altering the others.
6. **Start untangled.** Most cloth contact methods only preserve a valid state; a garment that begins inside the body stays there.

## Pitfalls

- **Plain PBD stiffness in [0, 1]** has no units: the effect depends on both iterations and step. Presets do not transfer between projects or frame rates.
- **Damping by scaling velocity after adding gravity** also scales gravity. A 2% cut makes a hanging weight sag 2% too little, which is easy to mistake for a compliance error. Damp relative motion instead.
- **Zero compliance is not infinitely stiff** when unconverged. Long ropes pinned at one end still stretch, since corrections travel one link per iteration. Add long-range attachments to the pin.
- **Mesh-aligned stiffness.** Springs along the edges of a regular triangulation make cloth fold along diagonals. Use a continuum triangle model or an irregular mesh.
- **Parallel constraint solves** need graph colouring. Averaging Jacobi updates instead makes the material softer unless over-relaxed, so the CPU and GPU versions differ.
- **Inverted tetrahedra** under neo-Hookean energy give a logarithm of a negative volume. Use an energy that is defined through inversion, or a filtered line search.
- **Contact thickness larger than edge length** makes neighbouring triangles repel each other. Exclude adjacent features, or lower the thickness.

## Verify

- **One hanging mass**: static stretch equals `compliance * m * g`. The result must be the same for 1 or 20 iterations and for 1 or 10 substeps.
- **Hanging chain** of `n` equal links with stiffness `k`: total stretch is `m*g*n*(n+1)/(2k)`; the top link carries all the weight.
- **Cantilever strip**: tip sag of a thin beam under its own weight approaches `rho*g*A*L⁴/(8*E*I)` for small deflections. Refine the mesh and watch it converge from below for linear tetrahedra.
- **Free fall and spin**: without external contact, linear and angular momentum are constant. PBD variants with global velocity damping fail this visibly.
- Volume of a squeezed soft cube changes in line with its Poisson ratio.
- Drape on a sphere and render from below as well as above. Penetrations hide on the far side.

## References

- [Macklin, Müller and Chentanez, XPBD](https://matthias-research.github.io/pages/publications/XPBD.pdf)
- [Macklin et al., Small steps in physics simulation](https://matthias-research.github.io/pages/publications/smallsteps.pdf)
- [Incremental potential contact](https://ipc-sim.github.io/)
