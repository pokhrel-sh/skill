---
name: compose-usd-scenes
description: Structure OpenUSD assets and shots with references, payloads, variants and layers so teams can override without copying, and explain why an override is ignored. Use when an opinion has no effect, a referenced asset is empty or 100 times too large, scenes load slowly, or instances cannot be edited. Not for single-model delivery to the web; see validate-and-repair-gltf-files.
license: MIT
metadata:
  subcategory: interchange
  technologies: openusd, python
  stage: design
  level: senior
  environment: any
  tools: usdview, usdcat, usdchecker
  outputs: asset and shot layer structure, override rules, validation output
  related: optimize-enormous-asset-libraries, enforce-3d-asset-standards, simulate-robots-in-isaac-sim, automate-headless-blender-pipelines, render-massive-instanced-scenes
  version: '1.0'
  provenance: original
---

# Compose USD scenes

Every value in USD is the strongest opinion among many. Design where opinions live, and debugging becomes reading a list instead of guessing.

## Strength order

LIVERPS, strongest first: **L**ocal (including sublayers), **I**nherits, **V**ariant sets, r**E**locates, **R**eferences, **P**ayloads, **S**pecialises. It applies recursively inside each arc.

The most surprising result: a value written directly in the shot layer beats the same value inside a variant. Once somebody sets it locally, switching variants appears to do nothing.

## Workflow

1. **Give each asset one entry file** holding a single root prim, `defaultPrim`, `metersPerUnit`, `upAxis`, a kind of `component`, and variant sets. Geometry and materials sit behind it in their own files.
2. **Put heavy geometry behind a payload**, with extents authored on the entry prim, so scenes open unloaded with correct bounding boxes.
3. **Reference assets into assemblies; sublayer departments into shots.** Sublayers combine opinions on the same scene; references place a scene somewhere.
4. **Author with relative, anchored paths** such as `./chair.usda`.

   ```python
   from pxr import Usd, UsdGeom

   stage = Usd.Stage.CreateNew("room.usda")
   UsdGeom.SetStageMetersPerUnit(stage, 1.0)
   UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.y)
   world = UsdGeom.Xform.Define(stage, "/World")
   stage.SetDefaultPrim(world.GetPrim())
   chair = UsdGeom.Xform.Define(stage, "/World/Chair_01").GetPrim()
   chair.GetReferences().AddReference("./chair.usda")
   chair.SetInstanceable(True)
   stage.Save()
   ```

5. **Choose the instancing type**: `instanceable` for assets in the hundreds to thousands, `PointInstancer` for foliage and debris.
6. **Trace a value** when an override fails:

   ```python
   for spec in prim.GetAttribute("inputs:roughness").GetPropertyStack():
       print(spec.layer.identifier, spec.path, spec.default)
   ```

   The first line printed wins.
7. **Deliver** a flattened copy with `usdcat --flatten` only at the boundary with a tool that cannot compose. Flattening destroys the layer structure.

## Pitfalls

- **Units are metadata and are not converted.** A cube 2 units wide in a centimetre asset, referenced into a metre stage, measured 2 metres. Add a corrective scale on the referencing prim or standardise the library.
- **An omitted `metersPerUnit` means 0.01**, and an omitted `upAxis` means Y. Blender exports Z-up with 1.0 unless orientation conversion is enabled.
- **A reference to a file with no `defaultPrim`** and no explicit path yields an empty prim and only a warning.
- **You cannot author below an instance.** It raises "authoring to an instance proxy is not allowed". Override on the instance root, use a variant, or turn off instancing for that copy.
- **Primvars inherit down the hierarchy; most attributes do not.** Setting a display colour on a parent works for that reason alone.
- **UsdPreviewSurface is the common ground for materials.** Renderer-specific networks look right in only one application.

## Verify

- Run `usdchecker` on the entry file and on the final shot.
- Open with payloads unloaded: bounds and hierarchy are complete, and the time to open is recorded.
- Switch each variant and look at the result from several angles in `usdview`, and in the actual target renderer.
- Move the whole folder elsewhere and open it again. No path is missing.

## References

- [USD glossary: LIVERPS and composition arcs](https://openusd.org/release/glossary.html)
- [Linear units](https://openusd.org/release/api/group___usd_geom_linear_units__group.html)
- [UsdPreviewSurface specification](https://openusd.org/release/spec_usdpreviewsurface.html)
- [USD command-line tools](https://openusd.org/release/toolset.html)
