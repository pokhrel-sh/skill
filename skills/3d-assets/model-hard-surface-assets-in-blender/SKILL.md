---
name: model-hard-surface-assets-in-blender
description: Build machined, moulded or fabricated objects in Blender with a non-destructive modifier stack that shades cleanly and exports correctly. Use when bevels vanish or come out uneven, flat panels show smudgy gradients, booleans leave shading artefacts, or a prop looks like plastic blocks. Not for car bodies with flowing surfaces; see model-realistic-vehicles.
license: MIT
metadata:
  subcategory: modeling
  technologies: blender
  stage: implement
  level: mid
  environment: blender 4.2 or later
  tools: blender
  outputs: hard-surface model with clean shading, applied export copy
  related: model-realistic-vehicles, inspect-3d-assets-from-multiple-angles, bake-high-to-low-poly-maps, fix-normal-map-problems, script-blender-with-python
  version: '1.0'
  provenance: original
---

# Model hard-surface assets in Blender

The finished model reads as manufactured: every edge catches a highlight, flat faces shade flat, and the modifier stack can still be changed until export.

## Workflow

1. **Collect dimensions before shapes.** Find one certain measurement (a screw head, a door handle, a rack unit at 44.45 mm) and scale all references to it. Work in metres.
2. **Block out with boxes and cylinders**, then check the silhouette from eight directions before adding a single bevel. Proportion errors survive every later step.
3. **Decide how each part would be made.** Sheet metal has a constant wall and a bend radius of roughly its own thickness. Injection-moulded plastic has draft, ribs and a parting line. Machined parts have crisp chamfers. This choice sets the edge widths.
4. **Apply scale (`Ctrl+A`, Scale) before bevelling.** Bevel width is measured in local space, so a box scaled 4x on X gets a bevel four times wider along that axis.
5. **Keep this stack order**: Mirror, Boolean, Bevel, Weighted Normal, Triangulate.

   ```python
   import bpy, math

   ob = bpy.context.object
   bevel = ob.modifiers.new("Bevel", "BEVEL")
   bevel.limit_method = "ANGLE"
   bevel.angle_limit = math.radians(30)
   bevel.width, bevel.segments = 0.002, 2
   normals = ob.modifiers.new("WeightedNormal", "WEIGHTED_NORMAL")
   normals.keep_sharp = True
   ```

6. **Shade smooth, then store sharp edges on the mesh** with Select Sharp Edges and Mark Sharp, or `mesh.set_sharp_from_angle(angle=...)`. Avoid Shade Auto Smooth in this stack: since Blender 4.1 it adds a "Smooth by Angle" modifier pinned to the end, so it runs after Weighted Normal however you order the rest.
7. **Break up repetition with function**: fasteners where loads are, vents where heat is, labels where hands go. Random greebles read as noise at any distance.
8. **Export from a duplicate** with modifiers applied. Keep the live-stack file as the source.

## Decisions

| Edge | Treatment |
|---|---|
| Seen close, on the silhouette | Real bevel, 2-3 segments |
| Seen close, interior panel line | Baked from a high poly, or a trim sheet |
| Never closer than a few metres | One-segment chamfer with weighted normals, no bake |

## Pitfalls

- **Clamp Overlap limits the whole object, not the crowded spot.** One 2 cm detail joined to a 1 m crate capped a 10 cm bevel at 1 cm everywhere. Split tiny parts into their own object, or turn the clamp off and fix the overlap.
- **Coplanar boolean cutters** give flickering, speckled results. Push the cutter a clear distance past the surface.
- **An n-gon on a flat face is fine; on a curved face it is a dent.** Reserve quad cleanup for curved regions.
- **Uniform bevel width everywhere** is the most recognisable amateur tell. Vary it by part and material.
- **Perfectly sharp edges** do not exist and will not pick up a highlight, so the form disappears under soft light.

## Verify

- Apply the `check_reflection_horizontal` MatCap and orbit slowly: bands stay straight across flat faces and bend only at bevels.
- Render clay under a raking light from the front, both sides, back, above and a low angle. No gradient crosses a plane.
- Duplicate, apply all modifiers and compare with the live version side by side. A difference means the stack order is wrong.
- Overlay a photo at the matching focal length and compare corner radii, not just the outline.

## References

- [Bevel modifier](https://docs.blender.org/manual/en/latest/modeling/modifiers/generate/bevel.html)
- [Weighted Normal modifier](https://docs.blender.org/manual/en/latest/modeling/modifiers/normals/weighted_normal.html)
- [Mesh normals editing](https://docs.blender.org/manual/en/latest/modeling/meshes/editing/mesh/normals.html)
