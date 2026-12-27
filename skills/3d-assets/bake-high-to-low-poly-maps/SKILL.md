---
name: bake-high-to-low-poly-maps
description: Bake normal, occlusion, curvature and position maps from a detailed mesh to a low-poly one without waves, missed rays or seams. Use when a bake shows skewed bolts, gradients on flat faces, black or rainbow patches, or lines along UV borders. Not for a normal map that baked well but renders wrong in the engine; see fix-normal-map-problems.
license: MIT
metadata:
  subcategory: surfaces
  technologies: blender, cycles
  stage: implement
  level: mid
  environment: blender with cycles
  tools: blender
  outputs: baked texture set, cage settings, comparison renders
  related: fix-normal-map-problems, uv-unwrap-for-texel-density, retopologize-high-poly-meshes, author-pbr-materials, automate-headless-blender-pipelines
  version: '1.0'
  provenance: original
---

# Bake high to low poly maps

Most bake errors are geometry errors. Fix the low poly, the cage or the seams before painting over anything in the texture.

## Workflow

1. **Freeze the low poly.** Final triangulation, final UVs, final normals. A different triangulation after baking moves shading and cannot be corrected in the map, so add a Triangulate modifier or triangulate the export copy before the bake.
2. **Match hard edges and seams.** Every sharp edge must be a UV seam with padding. The reverse is not required: seams on smooth areas are fine.
3. **Align the meshes** at the same origin, with scale applied on both, and offset only for exploded bakes.
4. **Explode or bake by part name** when pieces sit close together, so a strap does not project onto the jacket below.
5. **Set the ray distance.** Start with a cage extrusion about equal to the largest gap between the two surfaces, then set Max Ray Distance to roughly twice that.
6. **Bake with Cycles.** EEVEE stops with "Current render engine does not support baking". The target is the *active* image node in the low poly's material, and it needs no connection.

   ```python
   import bpy

   low, high = bpy.data.objects["low"], bpy.data.objects["high"]
   bpy.context.scene.render.engine = "CYCLES"
   image = bpy.data.images.new("normal", 2048, 2048, float_buffer=True, is_data=True)
   nodes = low.active_material.node_tree.nodes
   node = nodes.new("ShaderNodeTexImage")
   node.image = image
   nodes.active = node
   bpy.ops.object.select_all(action="DESELECT")
   high.select_set(True)
   low.select_set(True)
   bpy.context.view_layer.objects.active = low
   bpy.ops.object.bake(type="NORMAL", use_selected_to_active=True,
                       cage_extrusion=0.02, max_ray_distance=0.04, margin=16)
   image.filepath_raw, image.file_format = "//normal.png", "PNG"
   image.save()
   ```

   `float_buffer=True` makes that PNG 16-bit. An 8-bit normal map shows bands on large smooth curves.
7. **Bake occlusion at 128 samples or more**, and normals with very few, since a normal bake has no lighting noise.

## Reading the errors

| What you see | Cause | Fix |
|---|---|---|
| Slanted bolts and vents | Smooth normals average the ray direction | Add support edges, or blend in an object-normal cage |
| Gradients over flat faces | Low poly shading is not flat and the map compensates | Harden edges or weight normals, then rebake |
| Holes showing flat blue | Ray missed the high poly | More extrusion |
| Neighbouring parts imprinted | Ray went too far | Lower Max Ray Distance, or explode |
| Lines at island borders | Sharp edge without a seam, or low margin | Split UVs and raise margin |

## Pitfalls

- **Baking at final size hides aliasing.** Bake at twice the size and downsample, then renormalise the vectors.
- **DirectX engines need green flipped.** Set the G swizzle to -Y during the bake (`normal_g="NEG_Y"`) or flip on import, never both.
- **A bake pointed at an image another material uses** overwrites it. Create a new image for each run.
- **Mirrored low-poly halves** bake twice to the same pixels. Move one half's UVs exactly one tile sideways first.

## Verify

- Look at the map itself: a flat face away from edges is a single colour near (128, 128, 255).
- Render low poly plus maps next to the high poly from eight angles with one moving light. Highlights travel together.
- Inspect at grazing angles, where skewed details and seam lines appear first.
- Apply the map in the target engine once before baking the rest of the set.

## References

- [Cycles baking](https://docs.blender.org/manual/en/latest/render/cycles/baking.html)
- [MikkTSpace](https://github.com/mmikk/MikkTSpace)
- [Normal Map node](https://docs.blender.org/manual/en/latest/render/shader_nodes/displacement/normal_map.html)
