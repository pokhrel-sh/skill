---
name: implement-gpu-driven-rendering
description: Move culling, LOD selection and draw submission to the GPU with indirect draws, compaction, two-phase occlusion and meshlets. Use when CPU draw submission limits large scenes, when objects flicker for one frame after camera cuts, or when draws from an indirect buffer all use instance 0. For CPU-side culling see implement-frustum-and-occlusion-culling.
license: MIT
metadata:
  subcategory: pipelines
  technologies: vulkan, direct3d 12, hlsl, glsl, meshoptimizer
  stage: implement
  level: staff
  environment: any
  tools: renderdoc, pix, nsight graphics
  outputs: scene buffers, culling compute passes, indirect draw path, meshlet data
  related: implement-frustum-and-occlusion-culling, render-massive-instanced-scenes, implement-lod-and-hlod-selection, write-compute-shader-algorithms, profile-gpu-frames
  version: '1.0'
  provenance: original
---

# Implement GPU-driven rendering

End state: the CPU issues a handful of indirect calls per view, the GPU decides what is drawn, and counters prove nothing visible was discarded.

## Discover

- Confirm submission is the bottleneck. With 3,000 draws and a GPU-bound frame, this rewrite buys nothing.
- Count unique pipelines. Each needs its own indirect batch, so material consolidation and bindless textures come first.

## Workflow

1. **Persist the scene on the GPU**: instance transforms, bounds, mesh and material records in storage buffers. Upload only the changed ranges.
2. **Cull instances in compute** against the frustum, write surviving draw commands with an atomic counter, and draw with `vkCmdDrawIndexedIndirectCount` or `ExecuteIndirect` with a count buffer.
3. **Resolve occlusion in two phases**, so there is no one-frame lag:
   1. Draw what was visible last frame.
   2. Build a depth pyramid from that depth buffer.
   3. Test everything else against the pyramid, and draw the newly visible.
   4. Save the visibility bits for the next frame.
4. **Recover per-draw data.** Vulkan's `gl_InstanceIndex` includes `firstInstance`, so store the instance index there, with the `drawIndirectFirstInstance` feature. HLSL `SV_InstanceID` does not include the start value: use a root constant in the command signature, or `SV_StartInstanceLocation` from shader model 6.8.
5. **Go finer with meshlets** when large meshes are partly visible. Build with `meshopt_buildMeshlets`: 64 vertices and 126 triangles is NVIDIA's recommendation, 64/64 or 128/128 tends to suit earlier AMD GPUs. API limits are 256 of each in D3D12.
6. **Repeat for shadow views** with their own frusta, never the main camera's visibility.

## Pitfalls

- The indirect buffer needs a transition to the indirect-argument stage after the compute write. When it is missing, you get random draw counts, which can end in device loss.
- An atomic append beyond the buffer end is either clipped or corrupts memory. Clamp the count passed to the draw and report overflow.
- Depth pyramids for non-power-of-two targets lose edge texels with naive halving. Round the first level down to a power of two and reduce conservatively.
- Append order varies between frames. Blended draws and coplanar surfaces flicker unless sorted or written into stable slots.
- Clearing all visibility bits after a camera cut makes phase one draw nothing and phase two everything. That is correct, but it is your worst-case frame, so budget for it.
- Cone culling only pays when meshlets are built with a nonzero `cone_weight`, and it must be off for double-sided materials.

## Verify

- Add a mode that draws everything without culling, then diff it against the culled frame along a scripted camera path. Any difference is a false rejection.
- Freeze the culling camera and fly outside: only the frozen view's visible set may be drawn.
- Read back counters for tested, frustum-culled, occluded, drawn and overflowed objects, a few frames late, and chart them.
- Inspect the indirect buffer contents in RenderDoc, which expands each sub-draw.
- Compare total frame time on the CPU and GPU. Culling passes that cost more than the draws they remove should be disabled for that scene.

## References

- [GPU-driven rendering pipelines (SIGGRAPH 2015)](https://advances.realtimerendering.com/s2015/aaltonenhaar_siggraph2015_combined_final_footer_220dpi.pdf)
- [meshoptimizer clusterization](https://github.com/zeux/meshoptimizer#mesh-shading)
- [D3D12 mesh shader specification](https://microsoft.github.io/DirectX-Specs/d3d/MeshShader.html)
- [Indirect drawing in D3D12](https://learn.microsoft.com/en-us/windows/win32/direct3d12/indirect-drawing)
