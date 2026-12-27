---
name: script-blender-with-python
description: Write Blender Python that works from the UI and in the background, survives version upgrades and handles large meshes quickly. Use for "context is incorrect" poll errors, AttributeError on use_auto_smooth or Action.fcurves, stale matrix_world values, scripts that take minutes on dense meshes, or crashes after undo. Not for exit codes and render farms; see automate-headless-blender-pipelines.
license: MIT
metadata:
  subcategory: modeling
  technologies: blender, python, numpy
  stage: implement
  level: mid
  environment: blender 4.2 or later
  tools: blender
  outputs: version-tolerant script or extension, background test
  related: automate-headless-blender-pipelines, build-procedural-assets-with-geometry-nodes, enforce-3d-asset-standards, clean-broken-meshes
  version: '1.0'
  provenance: original
---

# Script Blender with Python

Prefer data access (`bpy.data`, `bmesh`) over operators (`bpy.ops`). Operators act on whatever the interface happens to have selected; data calls act on what you pass.

## Workflow

1. **Record the target version** with `bpy.app.version` and test on the oldest and newest you support. The API changes between minor releases.
2. **When an operator is unavoidable, supply its context** instead of changing the user's selection:

   ```python
   import bpy

   parts = [bpy.data.objects["Body"], bpy.data.objects["Lid"]]
   with bpy.context.temp_override(active_object=parts[0], selected_editable_objects=parts):
       bpy.ops.object.join()
   ```

3. **Read modified geometry through the dependency graph.** `ob.data` is the mesh before modifiers.

   ```python
   import bpy
   import numpy as np

   ob = bpy.context.object
   evaluated = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
   mesh = evaluated.to_mesh()
   co = np.empty(len(mesh.vertices) * 3, dtype=np.float32)
   mesh.vertices.foreach_get("co", co)
   co = co.reshape(-1, 3)
   evaluated.to_mesh_clear()
   ```

4. **Use `foreach_get` and `foreach_set` for bulk data.** They replace per-vertex Python loops and accept NumPy buffers of the matching type.
5. **Call `bpy.context.view_layer.update()`** after setting a transform and before reading `matrix_world`. Until then it returns the previous value.
6. **Store what you create.** `bpy.data.objects.new("Lamp", mesh)` may return `Lamp.001`. Keep the returned object; do not look it up by name.
7. **Package as an extension** with a `blender_manifest.toml` for 4.2 and later when others will install it.

## Version changes that break old code

| Old | Status in 5.3 | Use |
|---|---|---|
| `mesh.use_auto_smooth` | Removed (4.1) | `mesh.set_sharp_from_angle(angle=...)` with smooth shading |
| `action.fcurves` | Removed | `bpy_extras.anim_utils.action_get_channelbag_for_slot(action, slot).fcurves` |
| `armature.layers` | Removed (4.0) | `armature.collections` |
| `modifier["Socket_2"]` for Geometry Nodes | Removed | `modifier.properties.inputs` |
| `"BLENDER_EEVEE_NEXT"` | Only in 4.2 to 4.5 | `"BLENDER_EEVEE"` |

## Pitfalls

- **References die after undo, mode changes and collection growth.** Holding a vertex or a pose bone across `mode_set` can crash the process outright, not raise.
- **In Edit Mode `ob.data` is stale.** Use `bmesh.from_edit_mesh`, or leave the mode first.
- **`bm.verts[0]` raises** until `ensure_lookup_table()` is called, and again after topology changes.
- **An operator returning `{'FINISHED'}` proves only that it ran.** `{'CANCELLED'}` raises nothing, so check both the set and the result.
- **`hasattr(bpy.ops.mesh, "anything")` is always true.** To test for an operator, call `bpy.ops.mesh.NAME.get_rna_type()` and catch `KeyError`.
- **Threads that touch `bpy` cause random crashes.** Run several Blender processes instead.
- **`//` paths work in Blender's own file fields but not in the glTF or STL export operators.** Wrap them in `bpy.path.abspath()`.
- **Angles are radians in Python** while the interface shows degrees.

## Verify

- Run it with `blender -b --factory-startup --python-exit-code 1 --python SCRIPT.py`, which removes dependence on your add-ons, selection and preferences.
- Run twice on the same file: no duplicated objects, and orphan counts in `bpy.data` do not grow.
- Undo after running from the interface and confirm the scene returns intact.
- Render the affected object from two opposite sides. Flipped faces and missing materials raise no exception.

## References

- [Blender Python gotchas](https://docs.blender.org/api/4.3/info_gotcha.html)
- [Dependency graph API](https://docs.blender.org/api/current/bpy.types.Depsgraph.html)
- [Animation utilities](https://docs.blender.org/api/current/bpy_extras.anim_utils.html)
