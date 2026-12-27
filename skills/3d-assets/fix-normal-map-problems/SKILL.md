---
name: fix-normal-map-problems
description: Diagnose why a normal map looks inverted, washed out, seamed or blocky and correct the cause at its source. Use when dents look like bumps, light seems to come from the wrong side, a visible seam runs down a mirrored model, or shading differs between Blender, Unity, Unreal and a glTF viewer. Not for errors visible in the texture itself; see bake-high-to-low-poly-maps.
license: MIT
metadata:
  subcategory: surfaces
  technologies: gltf, blender, unity, unreal
  stage: debug
  level: mid
  environment: any
  tools: blender, gltf-transform
  outputs: diagnosis, corrected texture or import setting, before and after renders
  related: bake-high-to-low-poly-maps, author-pbr-materials, validate-and-repair-gltf-files, convert-fbx-to-gltf-faithfully, write-debuggable-shaders
  version: '1.0'
  provenance: original
---

# Fix normal map problems

Change one thing at a time under a single moving light. Several of these faults partly cancel, so two wrong settings can look almost right from the front.

## Workflow

1. **Isolate.** Replace the material with plain grey plus the normal map, no other textures, one directional light and strength 1.
2. **Swap in a known-good map**: a sphere bump pattern, or the Khronos `NormalTangentTest` asset. If that renders correctly, the texture is wrong; if not, the mesh or engine is.
3. **Match the symptom.**

   | Symptom | Likely cause | Test |
   |---|---|---|
   | Bumps read as dents under a light from above, but correct from the side | Green channel convention | Invert G |
   | Whole surface tilted, washed out, light offset everywhere | Texture decoded as sRGB | Flat areas must decode to (0, 0, 1) |
   | Correct on one half, reversed on the mirrored half | Tangent handedness lost | View tangent W as colour |
   | Faint seam at every UV border | Tangents generated differently from the bake | Regenerate with MikkTSpace |
   | Broad gradients on flat faces | Vertex normals or triangulation changed after baking | Compare with the bake mesh |
   | Blocks and rainbow speckles in highlights | Colour-oriented compression | Load the uncompressed file |
   | Blue missing or black | Two-channel format, Z not reconstructed | Check the shader's unpack |

4. **Fix at the source.** Correct the file or the import setting. Do not add a flip in one material, because the next material that uses the texture will be wrong.
5. **Repair glTF tangents** when the viewer cannot derive them:

   ```bash
   gltf-transform tangents input.glb output.glb --overwrite
   ```

6. **Record the convention** in the texture name or project standard so it is not flipped a second time.

## Conventions

- **OpenGL style, +Y up:** glTF, Unity, Blender, Godot.
- **DirectX style, -Y:** Unreal, 3ds Max by default. Unreal textures have a Flip Green Channel setting.
- **Blender 5.x** can read DirectX maps directly through the Convention setting on the Normal Map node. Exported files still need the target's convention.

## Pitfalls

- **An sRGB flat normal is not flat.** The value 128 decodes to about 0.216 instead of 0.5, tilting every pixel the same way. Teams often hide this by lowering strength, which leaves the tilt.
- **Flipping green on a map that includes text or directional detail looks fine at a glance.** Check with the light at 90 degrees to the previous test.
- **Averaging or resizing shortens vectors.** Renormalise after every resize, and store lost length as roughness if highlights sparkle at distance.
- **Overlaying two normal maps with a colour blend mode** flattens both. Use reoriented blending or add the partial derivatives.
- **Non-uniform object scale** bends normals in engines that skip the inverse transpose. Apply scale before suspecting the texture.
- **The Khronos validator's `MESH_PRIMITIVE_GENERATED_TANGENT_SPACE` warning** means the file relies on each viewer to generate tangents. It is a portability risk, not a broken file.

## Verify

- Orbit the light, not the camera, through 360 degrees around the asset. Shading on raised details follows the light from every direction.
- Place the same detail on both mirrored halves and compare them in one image.
- Render in the target engine and in a second viewer from the same angle and light, and compare.
- Turn the normal map off and on: the average brightness of flat areas does not change.

## References

- [glTF normal textures and tangent space](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#additional-textures)
- [MikkTSpace reference implementation](https://github.com/mmikk/MikkTSpace)
- [Khronos glTF sample assets](https://github.com/KhronosGroup/glTF-Sample-Assets)
