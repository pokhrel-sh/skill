---
name: clean-motion-capture-data
description: Turn raw optical, inertial or video-based capture into usable clips by removing spikes, flips, drift, jitter and foot slide without flattening the performance. Use when captured motion trembles, limbs flip for one frame, the actor drifts across the floor, or key counts make curves uneditable. Not for fitting motion to another skeleton; see retarget-animations-between-skeletons.
license: MIT
metadata:
  subcategory: animation
  technologies: blender, bvh, fbx
  stage: implement
  level: mid
  environment: any
  tools: blender
  outputs: cleaned clips, contact annotations, reduced curves
  related: retarget-animations-between-skeletons, rig-characters-for-games, build-animation-state-machines, inspect-3d-assets-from-multiple-angles
  version: '1.0'
  provenance: original
---

# Clean motion capture data

Repair errors in order of size: gaps and flips, then drift, then contacts, then noise. Filtering first smears a one-frame error over ten frames and makes it harder to find.

## Workflow

1. **Archive the raw take** with its frame rate, units, actor height and system. BVH files do not state their length unit, so check that the hip height is about half the actor's height before anything else.
2. **Trim** to the useful range plus one second on each side, which filters need at the boundaries.
3. **Remove flips.** Convert to quaternions and negate any quaternion whose dot product with the previous frame is negative. For Euler curves, use the Discontinuity (Euler) Filter in the Graph Editor. Do this before any smoothing.
4. **Fix spikes and gaps.** Flag frames where joint angular speed exceeds about 5 times the clip's 99th percentile. Delete them and interpolate gaps under roughly 0.2 s. Longer gaps need a pose borrowed from another take, or hand animation.
5. **Correct drift.** For inertial systems, use known contacts: the planted foot must not move, so subtract its displacement from the root path.
6. **Mark foot contacts and lock them.** Detect low speed and low height together, close holes shorter than 3 frames, and solve the leg to the locked position.
7. **Filter noise per body part.** Apply a zero-phase low-pass filter forward and backward so there is no delay. Start near 6 Hz for the spine and pelvis, 10-12 Hz for limbs, and higher for hands or impacts.
8. **Reduce keys last**, with an error limit measured at the hands and feet, not on each curve. A 0.5-degree error at the hip moves the foot by about 8 mm.

## Pitfalls

- **Global smoothing removes impact.** Punches, footfalls and claps contain high frequencies. Mask those frames out of the filter.
- **Resampling Euler curves through a flip** creates a full spin between two frames that were both correct.
- **30 fps capture of fast movement** has already lost the peak pose. Restore the extreme by hand; no filter can.
- **Locking the heel only** makes toes hover. Track heel, ball and toe contacts separately.
- **Perfectly still feet and head** look dead. Leave a small amount of sway when standing.
- **Fingers are commonly missing or guessed** by the solver. Replace them with authored poses instead of cleaning noise.

## Verify

- Overlay raw and cleaned wrist position curves. Peaks stay at the same frame, with height within a few percent.
- During contact, foot travel is under about 5 mm and the lowest vertex stays at floor level.
- Watch at full speed, then at quarter speed, from front, side and above, with the raw take as a ghost beside it.
- Ask someone who saw the session whether the acting is intact. Numbers cannot show lost intention.

## References

- [BVH format description](https://research.cs.wisc.edu/graphics/Courses/cs-838-1999/Jeff/BVH.html)
- [F-curve editing and filters in Blender](https://docs.blender.org/manual/en/latest/editors/graph_editor/fcurves/editing.html)
- [F-curve modifiers](https://docs.blender.org/manual/en/latest/editors/graph_editor/fcurves/modifiers.html)
