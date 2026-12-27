---
name: rig-characters-for-games
description: Build a skeleton and control rig that animators can use and an engine can import, with clean hierarchy, joint placement and bone axes. Use when an imported character has extra end bones, is 100 times too big, twists at the wrists, ignores root motion, or fails humanoid mapping. Not for weight painting; see fix-skin-weights.
license: MIT
metadata:
  subcategory: animation
  technologies: blender, unity, unreal, gltf, fbx
  stage: implement
  level: senior
  environment: game engine
  tools: blender, game engine
  outputs: deform skeleton, control rig, export preset, range-of-motion test clip
  related: fix-skin-weights, retarget-animations-between-skeletons, model-game-ready-characters, build-animation-state-machines, blend-inverse-kinematics-in-games
  version: '1.0'
  provenance: original
---

# Rig characters for games

Two rigs exist: a plain deform skeleton that ships, and a control rig that never leaves the authoring file. Most import problems come from exporting both.

## Workflow

1. **Get the engine's skeleton first.** If the project already has a hierarchy, match its names, parents and rest pose exactly. Animation sharing depends on it.
2. **Fix units before any bone exists**: metres, character near 1.7-1.8 m, feet at the origin, scale and rotation applied on mesh and armature.
3. **Create the root at the world origin on the floor**, then the pelvis as its child. Root motion is authored on the root; hip sway stays on the pelvis.
4. **Place joints at rotation centres, not at the middle of the volume.** The elbow and knee pivots sit toward the outside of the bend; the hip is in the femoral head, well below the waistline; the shoulder is inside the deltoid.
5. **Align roll consistently.** Blender bones point along local +Y. Set roll so fingers curl and knees bend about the same axis on both sides, then symmetrise.
6. **Add twist bones** for forearm and upper arm. Without them a 90-degree wrist turn collapses the skin like a wrapped sweet.
7. **Build controls on separate non-deforming bones** that drive the deform chain through constraints. Prefix or collect them so an export filter can find them.
8. **Export only what deforms.**

   | Exporter | Setting | Default to change |
   |---|---|---|
   | Blender FBX | Add Leaf Bones | On. It creates the extra `_end` bones |
   | Blender FBX | Only Deform Bones | Off |
   | Blender glTF | Export Deformation Bones Only | Off, so control bones ship too |

9. **Bake constraint-driven motion** to the deform bones on export, and test with a range-of-motion clip that takes every joint to its limit.

## Pitfalls

- **Armature object scale of 0.01 or 100** causes physics, attachments and retargeting to misbehave even if the mesh looks right. Apply it before animating, since doing so later does not rescale location keys.
- **Bones on constraints only move in the authoring tool.** An engine sees nothing until the result is baked.
- **Scaling a bone passes scale to its children**, and engines differ in how they combine it. Avoid animated non-uniform scale in the deform chain.
- **Unity's Humanoid type needs at least 15 mapped bones** and a valid T-pose. Missing upper chest or toes is acceptable; a missing required bone fails the avatar.
- **Changing bone names or order after animation** detaches clips. Freeze the hierarchy with a version number.
- **Sockets added in the engine** disappear if the skeleton is reimported as new. Put weapon and camera bones in the rig.

## Verify

- Compare the bone list in the engine with the approved list: count, names, parents.
- Play the range-of-motion clip and view shoulders, wrists, hips and neck from front, side, back and above.
- Play a walk with root motion on for 20 cycles. The character advances in a straight line and the capsule stays under it.
- Attach a cube to the hand at unit scale: it appears at its true size and orientation.

## References

- [Configuring a humanoid avatar in Unity](https://docs.unity3d.com/Manual/ConfiguringtheAvatar.html)
- [Bone roll in Blender](https://docs.blender.org/manual/en/latest/animation/armatures/bones/editing/bone_roll.html)
- [Skeletal meshes in Unreal Engine](https://dev.epicgames.com/documentation/en-us/unreal-engine/skeletal-mesh-assets-in-unreal-engine)
