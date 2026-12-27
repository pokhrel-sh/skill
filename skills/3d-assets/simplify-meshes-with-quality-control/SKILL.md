---
name: simplify-meshes-with-quality-control
description: Reduce triangle counts with measured error limits and image comparison, and understand why a simplifier stopped early. Use when a requested ratio is ignored, simplification opens cracks or smears textures, logos and faces degrade first, or a CAD import has millions of triangles. Not for producing a whole distance chain; see generate-lod-chains.
license: MIT
metadata:
  subcategory: optimization
  technologies: gltf-transform, gltfpack, meshoptimizer, blender
  stage: optimize
  level: mid
  environment: any
  tools: gltf-transform, gltfpack, blender
  outputs: simplified mesh, before and after metrics, comparison renders
  related: generate-lod-chains, retopologize-high-poly-meshes, inspect-3d-assets-from-multiple-angles, validate-and-repair-gltf-files, test-renderers-with-image-diffs
  version: '1.0'
  provenance: original
---

# Simplify meshes with quality control

Set an error budget in pixels at the closest view and let the triangle count follow. A ratio on its own says nothing about how the result looks.

## Workflow

1. **Baseline**: triangles, vertices after splitting, file size, frame time in the real scene, and reference renders. If the frame is limited by fill rate or draw calls, fewer triangles will not help.
2. **Turn pixels into an error limit.** World error allowed is the pixels you accept x visible height in metres at the closest distance / screen height in pixels. Divide by the mesh's size to get the relative error these tools take.
3. **Weld first.** Simplifiers treat split vertices as borders. `gltf-transform weld` merges only bitwise identical vertices, so remove needless hard edges and seams at the source.
4. **Run with both limits set.**

   ```bash
   gltf-transform weld input.glb welded.glb
   gltf-transform simplify welded.glb output.glb --ratio 0.25 --error 0.002
   gltfpack -i input.glb -o packed.glb -si 0.25 -se 0.002 -noq -kn -km
   ```

5. **Read what stopped it.** Whichever limit is reached first wins. The `gltf-transform` default error is 0.0001, so on the Khronos DamagedHelmet `--ratio 0.1` alone went from 15,452 triangles to only 15,203. With `--error 0.01` it reached 4,512.
6. **Protect what matters.** Split out faces, text, logos and silhouettes that sit near the camera, and give them their own ratio. In Blender, a vertex group on the Decimate modifier does this without splitting.
7. **Lock borders only for pieces that meet**: `--lock-border true` in glTF Transform, `-slb` in gltfpack. Modular tiles crack without it; isolated props waste triangles with it.
8. **Rebake normals from the original** when reduction goes beyond about half.

## Decisions

| Mesh | Better first move |
|---|---|
| CAD with fillets and threads | Remove small features and hidden parts, then retessellate from the solid |
| Flat areas with too many triangles | Planar dissolve at 1-5 degrees |
| Dense uniform scan | Edge collapse, then bake |
| Skinned character | Manual loop removal; collapse damages joints |

## Pitfalls

- **Thin features vanish before large ones look rough.** Wires, railings and leaves have low geometric error; exclude them or replace them with cards.
- **`-sa` in gltfpack disregards quality** to hit the ratio. Use it for distant or collision meshes only.
- **Error measured on position ignores texture sliding.** Check patterned areas and UV seams separately.
- **Simplifying an already simplified file** compounds error. Always start from the source.
- **`gltf-transform optimize` simplifies by default**, at a tight error, together with joining and palette changes. Pass `--simplify false` if the counts must not move.

## Verify

- Render original and result with identical cameras from at least eight angles plus the closest gameplay view. Compare silhouettes first, then a difference image.
- Alternate the two images in place. Popping that is visible at gameplay distance fails, whatever the metric says.
- Look at UV seams, holes and tangents at grazing angles.
- Measure frame time again in the same scene, and record both numbers with the settings used.

## References

- [glTF Transform CLI](https://gltf-transform.dev/cli)
- [gltfpack options](https://meshoptimizer.org/gltf/)
- [Decimate modifier](https://docs.blender.org/manual/en/latest/modeling/modifiers/generate/decimate.html)
