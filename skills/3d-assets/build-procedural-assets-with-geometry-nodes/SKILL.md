---
name: build-procedural-assets-with-geometry-nodes
description: Design Blender Geometry Nodes assets with stable, documented parameters that artists can drive and scripts can batch, and that export intact. Use when a node setup exports as an empty mesh, randomness reshuffles when one slider moves, the viewport stalls, or modifier inputs cannot be set from Python after upgrading Blender. Not for terrain noise; see generate-procedural-terrain.
license: MIT
metadata:
  subcategory: modeling
  technologies: blender, geometry-nodes, python, gltf
  stage: implement
  level: senior
  environment: blender 4.2 or later
  tools: blender
  outputs: node group asset, parameter table, exported variants
  related: script-blender-with-python, automate-headless-blender-pipelines, build-modular-environment-kits, render-massive-instanced-scenes, generate-procedural-terrain
  version: '1.0'
  provenance: original
---

# Build procedural assets with Geometry Nodes

Treat the node group as a small public API: few inputs, safe ranges, predictable output, and an export path that has been tested.

## Workflow

1. **Name the use before the nodes.** List the 3-8 decisions a user will make (length, post spacing, seed, damage). Everything else is a constant inside the group.
2. **Set units, minimum, maximum and default on each group input.** Mark lengths as Distance so they display in scene units. Extreme values must not hang Blender, so clamp counts.
3. **Build on points and instances.** Distribute, instance, and vary with attributes. Realise only when a later node truly edits the mesh, because realising multiplies memory by the instance count.
4. **Give random values a stable identity.** Drive Random Value's ID from something tied to the element, such as a stored index or a curve parameter, and offset the seed for each use. Otherwise removing one post reshuffles all of them.
5. **Store UVs explicitly.** Use Store Named Attribute with a 2D vector on the Face Corner domain. Primitive nodes output their UV map as a socket, and it is lost unless stored.
6. **Assign materials inside the group**, exposed as material inputs.
7. **Set inputs from scripts in the way the version expects**:

   ```python
   import bpy

   def set_input(modifier, label, value):
       sockets = modifier.node_group.interface.items_tree
       ident = next(s.identifier for s in sockets
                    if s.item_type == "SOCKET" and s.in_out == "INPUT" and s.name == label)
       if hasattr(modifier, "properties"):              # tested on 5.3
           getattr(modifier.properties.inputs, ident).value = value
       else:                                            # 4.x custom-property style
           modifier[ident] = value
           modifier.id_data.update_tag()
   ```

8. **Pick the export route** from the table below and test it on the smallest case.

## Decisions

| Goal | Route |
|---|---|
| One merged static mesh | Realize Instances as the last node, export with Apply Modifiers |
| Keep instances as separate nodes in glTF | Apply Modifiers plus the exporter's Geometry Nodes instances option (`export_gn_mesh`) |
| Few variants, artist-picked | Bake each to a mesh object and version the results |

## Pitfalls

- **Unrealised instances export as nothing.** With Apply Modifiers alone, the glTF exporter logged "has no primitives and will be omitted" and still wrote a file. With modifiers not applied it exports only the original base mesh.
- **`modifier["Socket_2"] = 5` raises "id properties not supported for this type"** in Blender 5.3. Tutorials written for 4.x all use that form.
- **Socket identifiers are not labels.** They survive renaming but change if the input is deleted and recreated, so look them up by name.
- **Custom attributes are dropped on glTF export** unless Attributes is enabled and the name starts with an underscore.
- **Boolean and high-resolution volume nodes** dominate evaluation time. Turn on the Timings overlay and move them behind a preview switch.

## Verify

- Sweep each parameter through minimum, default and maximum in a headless render, and look at every image, not just the default.
- Change the length by one unit: existing elements keep their variation.
- Reimport the export into an empty scene and compare triangle count and bounds with the evaluated object.
- Orbit the result, checking underneath and at both ends, where spacing remainders usually show.

## References

- [Realize Instances node](https://docs.blender.org/manual/en/latest/modeling/geometry_nodes/instances/realize_instances.html)
- [Geometry Nodes inspection and timings](https://docs.blender.org/manual/en/latest/modeling/geometry_nodes/inspection.html)
- [Blender glTF export options](https://docs.blender.org/manual/en/latest/addons/scene_gltf2.html)
