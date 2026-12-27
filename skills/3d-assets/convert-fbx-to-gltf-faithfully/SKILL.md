---
name: convert-fbx-to-gltf-faithfully
description: Convert FBX models and animation to glTF without losing scale, pivots, materials, blend shapes or clips, and prove nothing changed. Use when a converted model is 100 times too large, lies on its side, turns grey, loses its animations, or has distorted bones. Not for checking an existing glTF; see validate-and-repair-gltf-files.
license: MIT
metadata:
  subcategory: interchange
  technologies: fbx, gltf, blender
  stage: migrate
  level: mid
  environment: any
  tools: blender
  outputs: glb file, loss report, side-by-side renders
  related: validate-and-repair-gltf-files, author-pbr-materials, retarget-animations-between-skeletons, automate-headless-blender-pipelines, compress-gltf-textures-with-ktx2
  version: '1.0'
  provenance: original
---

# Convert FBX to glTF faithfully

FBX and glTF disagree about units, axes, materials and animation. Something always changes in conversion; the job is to know what and to decide it.

## Discover

- **Ask for the native file.** Exporting glTF straight from the source application avoids one lossy step.
- Open the FBX and record: size in centimetres, up axis, mesh, bone, blend shape and clip counts, frame rate, material names, texture paths, and whether textures are embedded.

## Workflow

1. **Convert units once.** FBX normally counts in centimetres; glTF is always metres with +Y up and the front facing +Z. The result should have vertices in metres and node scale 1, not 0.01 parents hiding the difference.
2. **Import in Blender with both importers if one fails.** `bpy.ops.wm.fbx_import` is the newer native importer; `bpy.ops.import_scene.fbx` is the older Python add-on, which offers bone-axis options. They differ in bone orientation and unusual pivots, so compare.
3. **Rebuild materials instead of trusting them.** FBX commonly stores Phong values. Shininess has no exact roughness equivalent, and metallic is usually absent. Plug base colour, a combined occlusion-roughness-metallic image, normal and emissive into Principled BSDF.
4. **Fix normal map direction** if the textures came from a DirectX-convention pipeline.
5. **Put every clip on the NLA.** Blender's glTF exporter writes the active action plus actions in NLA tracks. In a test with two actions, the one that was neither active nor in a track was left out silently, even with a fake user.
6. **Export with explicit options:**

   ```python
   import bpy

   out = bpy.path.abspath("//model.glb")  # the exporter does not expand "//" itself
   bpy.ops.export_scene.gltf(filepath=out, export_format="GLB",
                             export_animation_mode="ACTIONS", export_def_bones=True,
                             export_extras=True, export_tangents=True, export_apply=False)
   ```

7. **Compare the inventories** from Discover with the output, and list every loss for the owner.

## Pitfalls

- **`export_apply=True` removes blend shapes.** With it, a mesh with shape keys and a subdivision modifier exported with no morph targets. Apply modifiers before the keys exist, or leave it off.
- **Custom properties are off by default** (`export_extras`), so gameplay tags vanish.
- **Leaf bones** added by the FBX exporter arrive as extra joints. Enable Ignore Leaf Bones on import.
- **More than four weights per vertex** are cut to the strongest four on export.
- **Constraints, layered textures, lights and curves** have no core glTF equivalent. Bake them or drop them deliberately.
- **FBX2glTF** is still quoted in tutorials. Facebook's repository has long been dormant; the Godot project maintains a fork.
- **Resampling at 24 fps** a clip made at 30 or 60 shifts contacts. Set the scene frame rate before import.

## Verify

- `size_metres_xyz` from `scripts/inspect_gltf.py` in `validate-and-repair-gltf-files` equals the FBX size divided by 100.
- Counts of meshes, joints, morph targets, clips and clip durations match the list, or appear in the loss report.
- Render FBX and GLB from the same eight cameras, in clay and with materials, and view them in pairs.
- Scrub each clip at its first, middle and last frame in both files and compare hands, feet and face.

## References

- [Blender glTF import and export](https://docs.blender.org/manual/en/latest/addons/scene_gltf2.html)
- [Scene export operators](https://docs.blender.org/api/current/bpy.ops.export_scene.html)
- [FBX2glTF, Godot fork](https://github.com/godotengine/FBX2glTF)
- [glTF coordinate system and units](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#coordinate-system-and-units)
