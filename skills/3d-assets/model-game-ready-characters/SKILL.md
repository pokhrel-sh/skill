---
name: model-game-ready-characters
description: Produce a character mesh that deforms, streams and renders well in a real-time engine, covering topology at joints, budgets, material slots, modular outfits and hair. Use when elbows collapse in animation, a character costs too many draw calls, clothing clips through the body, or an artist asks how many triangles a hero needs. Not for the skeleton; see rig-characters-for-games.
license: MIT
metadata:
  subcategory: modeling
  technologies: blender, unity, unreal, gltf
  stage: implement
  level: senior
  environment: game engine
  tools: blender
  outputs: low-poly character, material slot plan, deformation test renders
  related: rig-characters-for-games, fix-skin-weights, retopologize-high-poly-meshes, generate-lod-chains, set-game-frame-and-memory-budgets
  version: '1.0'
  provenance: original
---

# Model game-ready characters

The mesh is done when it survives extreme poses inside its budget, not when the bind pose looks good.

## Workflow

1. **Get the budget as screen height, not only triangles.** A character filling the frame in dialogue and one 80 pixels tall in a crowd are different assets. Agree on triangles for LOD0, material slots, texture sets, bone count and influences per vertex before modelling.
2. **Choose the bind pose for the most-used motion.** An A-pose with arms about 45 degrees down halves the shoulder deformation for walking and idling. A T-pose suits retargeting tools and climbing or reaching sets. Bend elbows and knees slightly so inverse kinematics knows which way to fold.
3. **Place loops where skin compresses.** Use at least three loops across an elbow, knee or finger joint, spaced wider on the outside of the bend. Run closed loops around the eyes and mouth, and carry the shoulder loop over the deltoid into the armpit.
4. **Spend triangles on the silhouette and the face**, then on hands. Back of the head, inner thighs and soles are where they can be recovered.
5. **Delete hidden skin** under permanent clothing. For swappable outfits, split the body into regions the game can hide, with the cut line under a cuff or belt.
6. **Plan material slots.** Each slot is at least one draw call per pass, including every shadow cascade. Skin, opaque outfit and alpha-tested hair is a sensible ceiling; merge the rest into an atlas.
7. **Build hair as cards** in layers from scalp outward, with vertex order matching inner to outer so blended strands sort plausibly.
8. **Mirror UVs only where nothing is asymmetric.** Never across the centre of the face, since a mirrored scar or normal-map seam lands on the most-watched line of the model.
9. **Pose-test before baking**: arms overhead, deep squat, 90-degree elbow, full fist, head turn of 80 degrees.

## Pitfalls

- **Vertex counts in the modelling tool mislead.** UV seams, hard edges and material borders split vertices on export. A 482-vertex sphere exports as 559 smooth-shaded and 1,984 flat-shaded.
- **Clothing modelled as a tight second skin** clips however it is weighted. Remove the body below it or leave a centimetre or so of clearance at joints.
- **Facial loops added late** force a new bake and new blend shapes. Decide on facial animation before retopology.
- **Applying modifiers at export discards shape keys** in Blender's glTF exporter. Apply them to the base first, then create the blend shapes.
- **Eyes as painted spheres** look dead. Separate the cornea bulge, and give the lid line a small wet-edge strip.

## Verify

- Render the five test poses from front, side and three-quarter in clay. Volumes at the elbow and buttock do not pinch to a point.
- Import into the engine and read the vertex and draw counts there, with shadows on.
- View at the actual gameplay distance and field of view, in motion, beside a finished character.
- Swap every outfit combination on the same animation and scan for skin poking through.

## References

- [glTF 2.0 skinning](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#skins)
- [Skeletal meshes in Unreal Engine](https://dev.epicgames.com/documentation/en-us/unreal-engine/skeletal-mesh-assets-in-unreal-engine)
- [Blender retopology tools](https://docs.blender.org/manual/en/latest/modeling/meshes/retopology.html)
