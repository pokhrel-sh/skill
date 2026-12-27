---
name: clean-broken-meshes
description: Repair duplicate vertices, flipped faces, holes, internal faces, zero-area triangles and non-manifold edges in the right order. Use when booleans fail, faces vanish in the engine, shading shows black patches, "non-manifold" or "degenerate" warnings appear, or an importer rejects a mesh. Not for scanner noise; see clean-3d-scans. Not for wall thickness; see prepare-meshes-for-3d-printing.
license: MIT
metadata:
  subcategory: optimization
  technologies: blender, python
  stage: debug
  level: mid
  environment: blender
  tools: blender
  outputs: repaired mesh, defect counts before and after
  related: clean-3d-scans, prepare-meshes-for-3d-printing, validate-and-repair-gltf-files, script-blender-with-python, inspect-3d-assets-from-multiple-angles
  version: '1.0'
  provenance: original
---

# Clean broken meshes

Count the defects first and after every step. Repair operations feed each other, so running them in the wrong order creates new damage.

## Workflow

1. **Duplicate the original and record**: vertex and face counts, bounding box, volume if closed, and the counts from this check.

   ```python
   import bmesh, bpy

   bm = bmesh.new()
   bm.from_mesh(bpy.context.object.data)
   print({
       "boundary_edges": sum(e.is_boundary for e in bm.edges),
       "non_manifold_edges": sum(not e.is_manifold for e in bm.edges),
       "flipped_pairs": sum(e.is_manifold and not e.is_contiguous for e in bm.edges),
       "loose_verts": sum(not v.link_edges for v in bm.verts),
       "zero_area": sum(f.calc_area() < 1e-12 for f in bm.faces),
       "signed_volume": bm.calc_volume(signed=True),
   })
   bm.free()
   ```

   Boundary edges are a subset of the non-manifold count. A negative volume on a closed mesh means it is inside out.
2. **Drop invalid data.** `mesh.validate(verbose=True)` returns True if it had to change something, such as a face using one vertex twice.
3. **Merge by distance**, with a tolerance derived from the model: start around 1/10,000 of its size and stay below the smallest real gap.
4. **Dissolve degenerate faces and delete loose geometry.** This comes after merging, because merging creates zero-area faces.
5. **Remove internal faces and duplicated shells.** Select edges shared by three or more faces; the hidden partition is attached there.
6. **Fill true holes.** Decide which openings are intended first. Bridge matching borders; use grid fill for smooth areas.
7. **Recalculate normals last.** Consistency is computed by walking across shared edges, so it only works once pieces are connected.
8. **Clear stale custom normals** if black patches remain, then restore sharp edges.

## Pitfalls

- **Viewing with backface culling off hides flips.** Blender draws both sides, engines usually do not. Turn on the Face Orientation overlay: red outside is wrong.
- **Merging fuses surfaces that only touch**: a closed book, a coat on a body, coins in a pile. Separate by loose parts before merging.
- **Merge tolerance is absolute.** The default 0.0001 does nothing on a model in kilometres and destroys one modelled in metres that should be a ring.
- **Making a material double-sided to hide flips** costs fill rate, and lighting on the flipped faces remains wrong.
- **Foliage, cloth and hair cards are meant to be open.** Zero boundary edges is a goal for solids only.
- **Voxel remeshing to force a closed mesh** works, and removes sharp edges and creates unusable UVs. Reserve it for collision or printing.

## Verify

- Run the counting script again. For a solid: no boundary or non-manifold edges, no flipped pairs, positive volume.
- Compare the bounding box and volume with the recorded values. A change of more than a fraction of a percent needs an explanation.
- Render the `facing` mode of `inspect-3d-assets-from-multiple-angles` from all views, including below. Every visible pixel is green.
- Check that UVs and materials survived by rendering the textured model beside the original.

## References

- [Mesh clean-up operators](https://docs.blender.org/manual/en/latest/modeling/meshes/editing/mesh/cleanup.html)
- [BMesh module](https://docs.blender.org/api/current/bmesh.html)
- [trimesh repair and watertight checks](https://trimesh.org/trimesh.base.html)
