---
name: uv-unwrap-for-texel-density
description: Unwrap meshes with consistent pixels per metre, seams that hide, and padding that survives mipmapping. Use when one prop looks blurry beside another, checker squares change size across a model, colour bleeds along seams at a distance, or a lightmap shows dark lines. Not for sharing one texture between many assets; see build-trim-sheets-and-atlases.
license: MIT
metadata:
  subcategory: surfaces
  technologies: blender
  stage: implement
  level: mid
  environment: blender
  tools: blender
  outputs: packed UV layout, texel density report, checker renders
  related: build-trim-sheets-and-atlases, bake-high-to-low-poly-maps, author-pbr-materials, enforce-3d-asset-standards
  version: '1.0'
  provenance: original
---

# UV unwrap for texel density

Pick one density for the project, measure it, and allow exceptions only on purpose.

## Workflow

1. **Choose the density from the closest view.** Pixels needed per metre equals screen height in pixels divided by the height in metres visible at the closest camera distance. A common starting point is 512 px/m in third person and 1,024 in first person.
2. **Apply object scale first.** Unwrapping ignores object scale: a cube scaled 2x on Z measured 181 px/m on its sides and 256 on its caps while the UV editor looked perfect.
3. **Cut seams** along hard edges, under overhangs, on inner sides and at material changes. Every edge marked sharp needs a seam if a tangent-space normal map will be baked.
4. **Unwrap by shape.** Angle Based for organic forms, Conformal for simple mechanical ones, and Minimum Stretch (Blender 4.3 and later) when a long curved part distorts. The Python operator's default is not the same as the interface's, so pass `method` explicitly.
5. **Straighten** near-rectangular islands to the pixel grid. Diagonal straight edges look like stairs at low resolution.
6. **Equalise with Average Islands Scale**, then raise faces and hands, and lower soles and hidden backs, by a recorded factor.
7. **Pack with a pixel-based margin.**

   ```python
   import bpy

   TEXTURE, PADDING_PX = 2048, 8
   bpy.ops.uv.pack_islands(margin_method="FRACTION", margin=PADDING_PX / TEXTURE, rotate=True)
   ```

   In Fraction mode the margin is applied around each island, so two neighbours end up twice that distance apart.
8. **Measure** with the function below rather than by eye.

   ```python
   import math
   from mathutils.geometry import area_tri

   def density(ob, face, resolution):
       mesh, world = ob.data, ob.matrix_world
       p = [world @ mesh.vertices[i].co for i in face.vertices]
       t = [mesh.uv_layers.active.data[i].uv for i in face.loop_indices]
       area3 = sum(area_tri(p[0], p[i], p[i + 1]) for i in range(1, len(p) - 1))
       area2 = abs(sum(t[i].cross(t[(i + 1) % len(t)]) for i in range(len(t)))) / 2
       return resolution * math.sqrt(area2 / area3) if area3 else 0.0
   ```

## Pitfalls

- **Padding sized for the top mip only.** Each mip level halves it, so 8 px at 2048 is 1 px at 256. Budget 8-16 px at 2K, and fill it by dilation in the bake, not with a flat background colour.
- **`margin_method="SCALED"` is the default** and makes the gap depend on the layout, so the same number gives different padding on different assets.
- **Overlapping or mirrored islands in a lightmap channel** share light. Give lightmaps their own non-overlapping UV set, usually the second.
- **Many small islands cost memory twice**: padding wastes texture area, and each seam duplicates vertices on export.
- **Rotating islands of brushed metal or wood** turns the grain. Lock rotation for anisotropic materials.

## Verify

- Render the checker mode of `scripts/render_views.py` from `inspect-3d-assets-from-multiple-angles` and look at all sides: squares stay square and similar in size; text on the grid is not mirrored where text will exist.
- Report the area-weighted 10th and 90th percentile of density. Outside intended exceptions they fall within about 20% of the target.
- View the textured asset at three distances with mipmaps on. No light or dark lines appear along seams.

## References

- [Seams](https://docs.blender.org/manual/en/latest/modeling/meshes/uv/unwrapping/seams.html)
- [UV editing operators](https://docs.blender.org/manual/en/latest/modeling/meshes/uv/editing.html)
- [Khronos asset creation guidelines on UVs](https://github.com/KhronosGroup/3DC-Asset-Creation/blob/main/asset-creation-guidelines/RealtimeAssetCreationGuidelines.md)
