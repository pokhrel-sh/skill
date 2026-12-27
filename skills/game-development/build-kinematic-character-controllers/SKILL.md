---
name: build-kinematic-character-controllers
description: Build or repair a kinematic character controller with sweep-and-slide movement, ground detection, slopes, steps, snapping and moving platforms. Use when a character gets stuck on edges, bounces down slopes, flickers between grounded and airborne, climbs walls it should not, slides off platforms or pops up on stairs. Not for ragdolls, stacks or joints; see stabilize-game-physics.
license: MIT
metadata:
  subcategory: physics
  technologies: any, unity, unreal engine, godot
  stage: implement
  level: senior
  environment: any
  tools: physics debug drawing
  outputs: movement solver, tuned parameters, movement test course
  related: stabilize-game-physics, implement-fixed-timestep-loops, implement-game-camera-systems, implement-client-prediction-and-reconciliation, build-animation-state-machines
  version: '1.0'
  provenance: original
---

# Build kinematic character controllers

End state: a test course of slopes, steps, seams, corners and platforms is completed with no snags, no hops and a grounded state that changes only when the player would agree.

## Decisions

- **Kinematic or dynamic body?** Use kinematic when designers specify exact jump height and speed. Use a dynamic body when being pushed by the world is the game itself.
- **Built-in or custom?** Start from the engine's: Unity `CharacterController`, Unreal `CharacterMovementComponent`, Godot `CharacterBody3D`. Write your own for wall running, arbitrary gravity or rollback, where you need full control of the state.
- **Shape**: capsule in 3D, since it slides over seams. In 2D, a box with a slightly narrower ground probe avoids catching on tile corners.

## Workflow

1. **Build the test course first**: ramps at 15, 30, 44 and 46 degrees for a 45-degree limit, steps just below and above the limit, a flat floor made of separate tiles, an inside corner under 90 degrees, a low sloped ceiling, a lift and a turntable.
2. **Order each tick**: depenetrate, apply platform motion, probe ground, build velocity, sweep and slide, step up, snap down, publish state.
3. **Sweep and slide** at most four or five times:

   ```text
   repeat up to 5 times while remaining > epsilon:
       hit = sweep(shape, position, remaining)
       position += direction * max(hit.distance - skin, 0)
       remaining = leftover after hit
       one plane hit:   remaining = project onto plane
       two planes hit:  remaining = project onto cross(n1, n2)
       three planes:    stop
       if dot(remaining, original direction) <= 0: stop
   ```

   The crease case is what stops the vibration in acute corners.
4. **Treat steep slopes as walls.** Flatten their normal to horizontal before projecting, or walking into one lifts the character.
5. **Move along the ground plane.** Project input onto it and restore its length, so uphill speed matches flat speed if that is the intended feel.
6. **Snap to ground** only if grounded last tick, not jumping, and the ground is within the step height. This removes hops when cresting and descending.
7. **Step up** as up, forward, down sweeps, and accept only if the landing is walkable and progress was made.

## Pitfalls

- **Skin width of zero.** The sweep starts in contact and returns distance 0 forever. Unity advises at least 0.01 and above 10% of the radius; Godot's `safe_margin` defaults to 0.001.
- **Unity's `isGrounded` reflects the last `Move` only**, and needs downward motion in it. Apply a small constant downward velocity while grounded, and call `Move` once per frame.
- **Godot's `move_and_slide()` already multiplies by delta** and rewrites `velocity`. Passing in a velocity scaled by delta gives near-zero motion. `floor_snap_length` defaults to 0.1 m, too short for fast descents.
- **Interpolated mesh normals or triangle-edge hits** report tilted ground on a flat floor. Confirm with a short ray at the contact before changing state.
- **Jump and snap in one tick.** Snapping pulls the character back on the first jump frame; disable it for a few ticks after takeoff.
- **Platforms applied after movement** cause a one-tick lag that shows up as sliding. Add the platform's displacement at the contact point, including rotation, before your own move.
- **Coyote time and buffering are design values.** Keep them outside `isGrounded`, or animation and sound inherit the lie.

## Verify

- Run scripted inputs over the course at 30, 60 and 120 Hz ticks. Completion times agree within 2% and there are zero unexpected airborne ticks.
- Fuzz with random input for an hour in a real level and assert that the capsule never remains overlapped and never leaves the bounds.
- Measure jump apex against the `v² / 2g` prediction.
- Draw the capsule, contact normals and grounded colour, then play it at quarter speed and watch the feet on stairs and the seams.

## References

- [Unity Character Controller](https://docs.unity3d.com/6000.0/Documentation/Manual/class-CharacterController.html)
- [Godot CharacterBody3D](https://docs.godotengine.org/en/stable/classes/class_characterbody3d.html)
- [PhysX character controllers](https://nvidia-omniverse.github.io/PhysX/physx/5.4.1/docs/CharacterControllers.html)
