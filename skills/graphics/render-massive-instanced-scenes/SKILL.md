---
name: render-massive-instanced-scenes
description: Render hundreds of thousands to millions of repeated objects such as grass, trees, rocks, crowds or debris with compact instance data, chunked culling and distance strategies. Use when a forest or city drops the frame rate, instance buffers use gigabytes, foliage overdraw dominates, or distant instances jitter in large worlds.
license: MIT
metadata:
  subcategory: geometry
  technologies: hlsl, glsl, wgsl, unity, unreal, three.js
  stage: optimize
  level: senior
  environment: any
  tools: renderdoc, gpu profiler
  outputs: instance data layout, chunked culling, distance representation plan
  related: implement-gpu-driven-rendering, implement-lod-and-hlod-selection, create-impostors-and-billboards, implement-terrain-rendering, reduce-draw-calls-and-overdraw
  version: '1.0'
  provenance: original
---

# Render massive instanced scenes

End state: cost follows what is visible on screen rather than what exists in the world, and instance memory is budgeted in bytes per object.

## Discover

Find the limiting stage before changing anything. Shrink the viewport to a few pixels: if time barely drops, vertices or submission dominate; if it collapses, it is overdraw and shading. Grass and leaves are usually the second, and more instancing will not help them.

## Workflow

1. **Shrink the instance record.** A million 4x4 float matrices take 64 MB, read every frame. Position relative to a chunk in 16-bit fixed point, yaw, uniform scale and variation fit in 8 to 16 bytes. Rebuild the matrix in the vertex shader.
2. **Generate instead of storing** when placement is procedural: derive blades from a hash of the cell coordinate in compute, for visible cells only.
3. **Partition into chunks** of perhaps 16 to 64 m. Cull chunks first on the CPU or in compute, then individual instances. One draw for the whole forest has bounds that are never outside the view.
4. **Mind small meshes.** Instances with very few vertices leave vertex processing batches part-filled on many GPUs. Merge several grass blades or a tuft of debris into one mesh of roughly 64 to 256 vertices.
5. **Tier by distance**: full mesh, reduced mesh, impostor, then nothing or a ground colour that matches the average tint. Set the last tier by when the swap is invisible.
6. **Fade transitions with dithering**, and thin density gradually by a stable per-instance random value. When half the grass goes, widen the survivors to keep coverage.
7. **Cut overdraw**: fit card meshes to the opaque part of the texture, draw front to back by chunk, and prefer thin geometry to large transparent cards close to the camera.
8. **Limit shadows** to nearby chunks and the nearest cascades, with contact darkening further out.

## Pitfalls

- World-space positions in 32-bit floats jitter a few kilometres from the origin. Store chunk-relative offsets and subtract the camera position on the CPU in doubles.
- Instances sharing a mesh but not a texture break batches. Use texture arrays or bindless indices, with random tint from the instance hash.
- Per-instance random values from the buffer index change when compaction reorders the list, so plants shimmer. Hash the position or a stored ID.
- Library helpers often cull the whole batch from the base mesh's bounds. In three.js, call `computeBoundingSphere()` on an `InstancedMesh` after moving instances.
- Wind through a vertex shader needs last frame's displacement too, or temporal filtering smears the field.

## Verify

- Plot frame time against instance count at a constant visible count. It should be nearly flat.
- Show overdraw and chunk tier overlays from the worst viewpoint, which is grazing height through dense foliage.
- Fly at gameplay speed and record. Look for popping rings, density steps and shimmer.
- Teleport 20 km from the origin and compare stability with the origin.

## References

- [GPU Gems 2: inside Geometry Instancing](https://developer.nvidia.com/gpugems/gpugems2/part-i-geometric-complexity/chapter-3-inside-geometry-instancing)
- [three.js InstancedMesh](https://threejs.org/docs/#api/en/objects/InstancedMesh)
- [Unity: Graphics.RenderMeshIndirect](https://docs.unity3d.com/ScriptReference/Graphics.RenderMeshIndirect.html)
