---
name: stabilize-game-physics
description: Fix jittering stacks, exploding ragdolls, stretching joints, tunnelling and sinking bodies in PhysX, Jolt, Box2D or engine physics by correcting scale, mass, inertia and stepping before raising iterations. Use when crates vibrate, ropes or chains stretch, objects fly apart at spawn, fast bullets pass through walls, or physics breaks when the frame rate falls. Not for writing a solver; see build-rigid-body-solver.
license: MIT
metadata:
  subcategory: physics
  technologies: physx, jolt, box2d, unity, unreal engine, godot
  stage: debug
  level: mid
  environment: any
  tools: physics visual debugger
  outputs: diagnosed cause, corrected body and joint setup, stability test scenes
  related: build-rigid-body-solver, implement-fixed-timestep-loops, implement-collision-detection-broadphase, build-kinematic-character-controllers, simulate-arcade-and-realistic-vehicles
  version: '1.0'
  provenance: original
---

# Stabilize game physics

End state: each problem is reproduced in a tiny scene, fixed at its physical cause, and stays fixed at the lowest supported frame rate.

## Workflow

1. **Turn on collider, contact and joint drawing.** At least half of "solver bugs" are visible at once: overlapping shapes, a collider unlike the mesh, contacts that flicker.
2. **Isolate it** in an empty scene with the fewest bodies that still show it.
3. **Work through causes in this order**, retesting after each:
   1. *Step*: constant, and forces applied in the fixed step rather than per rendered frame.
   2. *Initial overlap*: spawned intersecting. Solvers resolve deep penetration in one step and launch the body.
   3. *Scale*: moving objects roughly 0.1 to 10 m, with gravity in the same unit.
   4. *Mass ratio*: bodies that touch or are jointed kept within about 10:1.
   5. *Inertia*: long thin or tiny bodies have a near-zero moment about one axis. Raise it.
   6. *Solver effort*: smaller steps first, iterations second.
4. **Prefer substeps to iterations.** For stiff stacks and chains, n substeps with one iteration converge much better than one step with n iterations, at similar cost. Box2D v3 recommends 4 substeps at 60 Hz.
5. **Save the scene as a regression test** with a measurable limit, such as "top box moves less than 1 cm in 10 s".

## Decisions

| Symptom | First thing to try |
|---|---|
| Explodes on spawn | Remove overlap; limit depenetration velocity (`maxDepenetrationVelocity` in Unity) |
| Resting objects buzz | Raise contact offset; check that contacts persist between frames; let bodies sleep |
| Heavy on light sinks or wobbles | Reduce the mass ratio; put the heavy body below |
| Rope or chain stretches | Fewer links, inertia scaled up, an extra distance constraint from end to end |
| Ragdoll spasms | Disable collision between jointed neighbours; loosen limits that begin violated |
| Bullet passes through | Raycast for projectiles; continuous detection for solid props; thicker walls |
| Character pushes crates to infinity | Limit the applied force; a kinematic body has infinite mass |

## Pitfalls

- **Moving a rigid body by its transform.** It teleports with no velocity, so contacts see only penetration. Use the kinematic target function, `MovePosition` in Unity.
- **Discrete mode misses, continuous mode sticks.** Speculative contacts can cause ghost hits on nearby edges. Enable per object, not globally.
- **Non-uniform scale on a parent** skews child colliders in some engines. Bake scale into the mesh.
- **Concave meshes on moving bodies** are unsupported or slow. Build them from convex pieces.
- **Snagging on flat tiles** comes from internal edges between shapes. Merge the colliders or use an edge chain or heightfield.
- **Raising gravity to fix floatiness** also increases contact load. Check scale first: a 10 m crate falls slowly because it is 10 m big.
- **Expecting cross-platform determinism.** Different compilers and engine versions diverge, even at the same step.
- **Damping as a cure** hides energy gain until gameplay adds more. Use it for air drag only.

## Verify

- Run each regression scene for 60 simulated seconds and record maximum speed, penetration depth and joint error.
- Repeat with rendering limited to 20 FPS and with a one-second hitch injected.
- Total kinetic energy of a settling scene decreases steadily and all bodies fall asleep.
- Watch the actual gameplay at normal speed: movement should still look weighty, not overdamped.

## References

- [PhysX best practices and troubleshooting](https://nvidia-omniverse.github.io/PhysX/physx/5.4.1/docs/BestPractices.html)
- [Box2D: Solver2D comparison](https://box2d.org/posts/2024/02/solver2d/)
- [Small Steps in Physics Simulation (paper)](https://mmacklin.com/smallsteps.pdf)
- [Jolt Physics documentation](https://jrouwe.github.io/JoltPhysics/)
