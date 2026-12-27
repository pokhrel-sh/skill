---
name: implement-hardware-ray-tracing
description: Integrate DXR or Vulkan ray tracing with correct acceleration structure builds, shader binding tables, any-hit use and coherence. Use when rays hit nothing or the wrong material, TLAS updates degrade performance over time, BLAS memory is too large, or shadow rays through foliage cost too much. For software traversal see build-bounding-volume-hierarchies.
license: MIT
metadata:
  subcategory: ray-tracing
  technologies: dxr, vulkan ray tracing, hlsl, glsl
  stage: implement
  level: staff
  environment: any
  tools: pix, nsight graphics, radeon raytracing analyzer
  outputs: acceleration structure manager, ray passes, shader binding table
  related: build-bounding-volume-hierarchies, implement-reflections-techniques, implement-real-time-global-illumination, synchronize-vulkan-barriers-and-queues, profile-gpu-frames
  version: '1.0'
  provenance: original
---

# Implement hardware ray tracing

End state: rays hit the same scene the rasteriser draws, structure builds fit a per-frame budget, and traversal cost is understood per pixel.

## Decisions

- **Inline ray queries** (`RayQuery`, `VK_KHR_ray_query`) for shadows, occlusion and anything with one simple material response. They work in existing compute shaders and need no shader table.
- **Ray tracing pipelines** when hits need many different material shaders. Add shader execution reordering when divergence shows in a profile: `HitObject` and `MaybeReorderThread` in shader model 6.9, or `VK_EXT_ray_tracing_invocation_reorder`. Devices may accept reordering as a no-op, so measure on each vendor.

## Workflow

1. **Build static bottom levels once** with `PREFER_FAST_TRACE` and `ALLOW_COMPACTION`. Read the compacted size after the GPU finishes, copy into a smaller buffer, then free the original.
2. **Update deforming meshes** in place with `ALLOW_UPDATE` and `PREFER_FAST_BUILD`. Rebuild them in rotation, because repeated refits keep the original topology and get slower as the pose drifts away.
3. **Rebuild the top level every frame.** It is cheap at typical instance counts, and refitting it after objects move gives poor trees.
4. **Suballocate one scratch buffer** and batch builds, with a barrier between bottom- and top-level builds and before the first trace.
5. **Mark geometry opaque** wherever possible. Any-hit shaders interrupt traversal. For foliage, use opacity micromaps (part of DXR 1.2) or opaque low-detail proxies in shadow rays.
6. **Use instance masks** to separate shadow casters, first-person geometry and ray-only proxies.
7. **Use early-out flags on visibility rays**: accept the first hit and skip closest-hit shading.
8. **Compute the binding table address from strides.** In D3D12 records align to 32 bytes and table starts to 64. In Vulkan read `shaderGroupHandleAlignment` and `shaderGroupBaseAlignment` from the device.

## Pitfalls

- The hit record index is `instanceOffset + geometryIndex * geometryMultiplier + rayType`. A multiplier left at 0 gives every geometry in a mesh the first material.
- Instance transforms are 3x4 **row-major** in both APIs. Copying a column-major matrix places objects near the origin or squashes them.
- Rays start inside the surface when raster and traced LODs differ, producing blotchy self-shadowing. Use the same LOD or a larger offset.
- `TraceRay` recursion consumes stack. Loop in ray generation and declare the smallest true recursion depth and payload size.
- Values kept live across a trace are spilled to memory. Recompute cheap ones after the call.
- Implicit texture derivatives do not exist in hit shaders. Choose the mip from ray cones, or textures alias and cost more bandwidth.

## Verify

- Trace primary rays from the camera and compare instance ID and depth with the raster image. Differences expose missing, misplaced or stale instances.
- Inspect both structure levels in PIX, Nsight or the Radeon Raytracing Analyzer, looking for overlapping bounds from long thin or merged meshes.
- Show a heat map of traversal steps or per-pixel time. Bright regions name the assets to fix.
- Move, spawn and delete objects for several minutes. Trace time and structure memory should return to their starting values.

## References

- [DirectX Raytracing functional specification](https://microsoft.github.io/DirectX-Specs/d3d/Raytracing.html)
- [Vulkan ray tracing guide](https://docs.vulkan.org/guide/latest/extensions/ray_tracing.html)
- [Best practices for using NVIDIA RTX ray tracing](https://developer.nvidia.com/blog/best-practices-for-using-nvidia-rtx-ray-tracing-updated/)
