---
name: prepare-meshes-for-3d-printing
description: Make a mesh printable at the right size with closed volumes, sufficient walls, sensible overhangs and working clearances, for filament or resin printers. Use when a slicer shows the model tiny, reports non-manifold edges, drops thin walls, fills a hollow part, or moving parts fuse together. Not for game or render cleanup; see clean-broken-meshes.
license: MIT
metadata:
  subcategory: interchange
  technologies: blender, stl, 3mf
  stage: release
  level: junior
  environment: desktop slicer
  tools: blender, slicer
  outputs: print-ready stl or 3mf, slicer preview check, test coupon
  related: clean-broken-meshes, clean-3d-scans, model-hard-surface-assets-in-blender, build-cad-geometry-kernels
  version: '1.0'
  provenance: original
---

# Prepare meshes for 3D printing

A slicer needs a solid, not a surface. The test is the layer preview, not the 3D view.

## Workflow

1. **Set the physical size.** STL has no unit field and slicers assume millimetres. Blender's STL exporter writes raw Blender units, so a 5 cm part modelled as 0.05 arrives as 0.05 mm. Export with scale 1000:

   ```python
   import bpy

   bpy.ops.wm.stl_export(filepath=bpy.path.abspath("//part.stl"), global_scale=1000,
                         export_selected_objects=True, apply_modifiers=True)
   ```

   Prefer 3MF where the tools support it, because it stores the unit.
2. **Make one closed volume per body.** No boundary edges, no internal faces, normals outward. Union overlapping shells; slicers disagree on whether an overlap is solid or empty.
3. **Check minimum features against the process.** These are starting points for common machines:

   | Feature | Filament, 0.4 mm nozzle | Resin |
   |---|---|---|
   | Supported wall | 0.8-1.2 mm (2-3 lines) | 0.5-0.8 mm |
   | Raised text stroke | 0.6 mm or more | 0.2-0.3 mm |
   | Clearance, sliding parts | 0.3-0.5 mm per side | 0.1-0.2 mm |
   | Unsupported overhang | up to about 45 degrees | Orientation dependent |

4. **Choose orientation before adding supports.** Layers split apart more easily than they tear along the plane, so lay hooks and clips flat. Put the best surface away from supports.
5. **Give it a flat base** of real area, and chamfer the bottom edge by about 0.5 mm to absorb first-layer spread.
6. **Hollow resin parts** with at least two holes, one near the lowest point, so uncured resin drains and suction does not pull the print off.
7. **Set mesh density by tolerance.** A chord deviation near 0.01-0.05 mm is below what most printers resolve. Beyond that, the file only slows slicing.
8. **Print a coupon** with the critical hole, pin and wall before the full job.

## Pitfalls

- **Holes come out undersized**, commonly by 0.1-0.4 mm on filament printers. Compensate in the model from the coupon's measurement.
- **Automatic repair guesses.** It may close an opening you wanted or delete a thin fin. Repair the source, then compare volumes.
- **Render detail does not print.** Normal and bump maps have no effect; displacement must be real geometry.
- **Applying a scale of 1000 in the scene as well as at export** produces a part a million times too large, or an import failure.
- **Fine points and blades** taper below nozzle width and disappear. Blunt them.
- **Structural, medical, food-contact or child-use parts** need qualified materials and review that this workflow does not provide.

## Verify

- Read the dimensions shown in the slicer against a ruler or the drawing.
- Step through the layer preview from bottom to top: no missing walls, no islands starting in mid-air, no unexpected infill inside hollow areas.
- Turn the model to look at the underside and inside a section cut.
- Measure the coupon with calipers and update clearances before committing hours of printing.

## References

- [Modelling with 3D printing in mind (Prusa)](https://help.prusa3d.com/article/modeling-with-3d-printing-in-mind_164135)
- [3MF core specification](https://github.com/3MFConsortium/spec_core/blob/master/3MF%20Core%20Specification.md)
- [3D Print Toolbox extension for Blender](https://extensions.blender.org/add-ons/print3d-toolbox/)
