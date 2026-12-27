---
name: retarget-animations-between-skeletons
description: Move animation from one skeleton to another with different proportions or axes while keeping foot contact, reach and character. Use when retargeted arms are rotated 90 degrees, feet slide or sink, hands miss props, or a purchased animation pack does not fit the character. Not for cleaning noisy capture; see clean-motion-capture-data.
license: MIT
metadata:
  subcategory: animation
  technologies: blender, unity, unreal
  stage: implement
  level: senior
  environment: any
  tools: blender, unreal, unity
  outputs: bone map, retargeted clips, contact error check
  related: rig-characters-for-games, clean-motion-capture-data, fix-skin-weights, build-animation-state-machines, blend-inverse-kinematics-in-games
  version: '1.0'
  provenance: original
---

# Retarget animations between skeletons

Rotations transfer; positions and contacts do not. Copy joint rotation relative to the rest pose, scale the root path, then restore contacts with inverse kinematics.

## Workflow

1. **Align rest poses.** Pose the source to match the target's rest pose (both T or both A) and store that as the reference. A T-pose clip on an A-pose rig otherwise lowers the arms by about 45 degrees in every frame.
2. **Map by chain, not by bone**: root, pelvis, spine, neck, head, clavicle, arm, leg, each finger. Chains tolerate a different number of spine or twist bones.
3. **Transfer the change from rest**, not the raw local rotation. With `S` as source, `T` as target and rotations in armature space:

   ```text
   delta      = S_pose * inverse(S_rest)
   T_pose     = delta * T_rest
   T_local    = inverse(T_parent_pose) * T_pose
   ```

   This removes the effect of different bone axes and roll.
4. **Scale only the root and pelvis translation**, by the ratio of leg lengths. Limb translation stays at the target's own rest offsets.
5. **Mark contacts on the source**: frames where foot speed is under a threshold and height is near the floor. Do the same for hands touching props or the body.
6. **Restore contacts on the target** by locking the ankle to its first contact position with inverse kinematics, blending in and out over 3-5 frames.
7. **Bake to keys** with visual transforms, then remove the constraints:

   ```python
   import bpy

   # Pose Mode, target armature active, bones selected
   bpy.ops.nla.bake(frame_start=1, frame_end=120, visual_keying=True,
                    clear_constraints=True, bake_types={"POSE"})
   ```

8. **Batch only after three contrasting clips pass**: a walk, a crouch and an overhead reach.

## Decisions

| Situation | Tool |
|---|---|
| Unity, both characters humanoid | Humanoid rig type; it stores motion in a normalised muscle space |
| Unreal, any skeletons | IK Rig on each side plus an IK Retargeter asset |
| Non-humanoid or offline library | Rest-relative transfer in Blender, baked |

## Pitfalls

- **Scaling the root by height instead of leg length** makes feet slide on characters with long torsos.
- **Fixing foot slide by moving the root** pops the camera. Lock feet through the leg chain.
- **Straight knees flip** when leg inverse kinematics is stretched to its limit. Lower the pelvis by a centimetre or two before solving.
- **Missing clavicle motion** makes raised arms look broken even when the arm rotation matches.
- **Root motion lives on different bones.** Some packs animate the hips and leave the root still; extract the ground-plane part first.
- **Contacts with the body** (hands on hips, crossed arms) need target-specific offsets for a bulkier character.
- **A pack's licence may limit redistribution** of retargeted clips; record it with the asset.

## Verify

- Plot foot height and horizontal foot speed: during contact, speed is near zero and height never goes below the floor.
- Play source and target side by side in sync from front and side, then from above to compare paths.
- Loop the walk ten times. There is no pop at the seam and no sideways drift.
- Pause on extreme frames and look at wrists, clavicles and knees from three angles.

## References

- [IK Rig retargeting in Unreal Engine](https://dev.epicgames.com/documentation/en-us/unreal-engine/ik-rig-animation-retargeting-in-unreal-engine)
- [Retargeting humanoid animation in Unity](https://docs.unity3d.com/Manual/Retargeting.html)
- [Blender Copy Rotation constraint](https://docs.blender.org/manual/en/latest/animation/constraints/transform/copy_rotation.html)
