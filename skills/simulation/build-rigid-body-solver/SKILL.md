---
name: build-rigid-body-solver
description: Write a rigid-body engine with stable rotation, contact constraints and Coulomb friction, tested against closed-form mechanics. Use when boxes jitter or sink in stacks, spinning objects speed up and explode, resting bodies creep down slopes, contacts bounce with resting restitution, or friction depends on the iteration count. Not for tuning an existing game engine, see stabilize-game-physics.
license: MIT
metadata:
  subcategory: physics
  technologies: c++, rust, any
  stage: implement
  level: senior
  environment: any
  tools: none
  outputs: integrator, contact solver, analytic mechanics test suite
  related: stabilize-game-physics, implement-collision-detection-broadphase, use-symplectic-integrators, simulate-soft-bodies-and-cloth, model-robot-dynamics
  version: '1.0'
  provenance: original
---

# Build a rigid-body solver

End state: a step loop whose single-body motion matches textbook mechanics, whose contacts satisfy the friction cone, and whose stacks come to rest.

## Workflow

1. **Get free motion right before any contact.** Semi-implicit Euler (velocity first, then position), quaternion orientation renormalised every step, and inertia rotated into world space with `R * I_body * R^T`.
2. **Handle the gyroscopic term deliberately.** Added explicitly it injects energy: a body with inertia 1, 2, 3 spinning at 5 rad/s near its middle axis gained 53% kinetic energy in 20 s at 60 Hz. Either solve it implicitly in body space with one Newton step, or drop it and accept the lack of precession.
3. **Generate contacts with persistence.** Clip faces to get a manifold of up to four points and give each a feature id, so impulses can be carried to the next step.
4. **Solve velocity constraints by sequential impulses.** For each contact, compute the change that zeroes relative velocity, add it to an accumulator, clamp the *accumulator*, and apply the difference:

   ```cpp
   float old = c.normalImpulse;
   c.normalImpulse = std::max(old - c.normalMass * (vn + bias), 0.0f);
   applyImpulse(a, b, c, (c.normalImpulse - old) * c.normal);
   ```

   Clamping each increment instead forbids corrections in the other direction and makes stacks jitter.
5. **Clamp friction to `mu * normalImpulse`** using the current accumulated normal impulse. Solve friction before normals in each iteration, so non-penetration has the last word.
6. **Warm start** from matching feature ids, then remove penetration with soft constraints or a separate position pass.
7. **Prefer substeps to iterations** for tall stacks and high mass ratios: splitting the step improves convergence more than the same number of extra sweeps.

## Pitfalls

- **Baumgarte bias adds energy.** Pushing penetration out through velocity leaves that velocity behind, so deep overlaps pop. Leave a small allowed slop, cap the push speed, or apply a relaxation pass without bias.
- **Restitution at rest.** Applied to every contact, gravity's per-step velocity is reflected and the body buzzes. Apply it only above an approach speed, commonly about 1 m/s, using the velocity from before the solve.
- **Box friction instead of a cone.** Clamping two tangent directions separately allows up to 1.41 times the friction along the diagonal, and objects slide in preferred directions. Clamp the tangent vector's length.
- **Heavy on light** converges slowly under Gauss-Seidel. Mass ratios above roughly 10 to 1 look like springy, sinking contacts. More iterations help linearly at best.
- **Thin boxes with tiny inertia** about one axis explode through joints before anything else does.
- **Normals flipping sign** between frames, from an ambiguous A-to-B convention, looks like random strong kicks.

## Verify

- **Projectile**: semi-implicit Euler falls `g*t*(t + h)/2`; match this discrete formula exactly, not the continuum one.
- **Block on an incline**: rests while `tan(angle) < mu`; beyond that it accelerates at `g*(sin(angle) - mu*cos(angle))`. Test within 1% either side of the threshold.
- **Sliding ball**: a solid sphere launched without spin ends rolling at 5/7 of its launch speed, whatever `mu` is. This checks friction, inertia and torque arm at once.
- **Rolling sphere** without slip accelerates at `5/7 * g * sin(angle)`.
- **Free asymmetric body**: the world angular momentum vector stays constant while the body tumbles about its middle axis.
- **Collision pairs**: total linear and angular momentum are unchanged to rounding for any restitution, and equal masses with restitution 1 exchange velocities.
- A ten-box stack has kinetic energy decaying to zero, with no lateral drift after a minute.

## References

- [Catto, Understanding constraints](https://box2d.org/files/ErinCatto_UnderstandingConstraints_GDC2014.pdf)
- [Catto, Modeling and solving constraints](https://box2d.org/files/ErinCatto_ModelingAndSolvingConstraints_GDC2009.pdf)
- [Solver2D comparison of contact solvers](https://box2d.org/posts/2024/02/solver2d/)
