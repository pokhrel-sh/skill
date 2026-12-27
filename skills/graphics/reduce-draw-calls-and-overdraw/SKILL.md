---
name: reduce-draw-calls-and-overdraw
description: Cut CPU submission cost and wasted pixel shading by batching, state sorting, depth ordering, cheaper transparency and tighter meshes, after proving which one limits the frame. Use when draw counts run into the thousands on weak CPUs, particles or foliage tank the frame rate up close, or full-screen UI layers cost milliseconds. For locating the bottleneck first see profile-gpu-frames.
license: MIT
metadata:
  subcategory: diagnosis
  technologies: vulkan, direct3d, opengl, unity, unreal
  stage: optimize
  level: mid
  environment: any
  tools: renderdoc, engine frame debugger
  outputs: draw and overdraw baseline, batching changes, transparency budget
  related: profile-gpu-frames, build-trim-sheets-and-atlases, implement-gpu-driven-rendering, optimize-games-for-low-end-hardware, render-massive-instanced-scenes
  version: '1.0'
  provenance: original
---

# Reduce draw calls and overdraw

End state: submission and shading each fit their budget, with counts and overdraw recorded before and after at the same cameras.

## Discover

- These are two separate problems. Draw calls cost **CPU** time; overdraw costs **GPU** pixel time. Shrink the window: if the frame speeds up, look at overdraw, otherwise at submission.
- Count state changes as well as draws. In Vulkan and D3D12, thousands of draws with one pipeline are cheap; hundreds that each change pipeline and descriptors may not be.

## Workflow

**For submission**

1. Sort opaque draws by pipeline, then material, then mesh, with coarse front-to-back buckets inside.
2. Instance repeated meshes. Merge small static meshes that share a material and lie close together, but keep merged bounds small enough to cull.
3. Consolidate materials through texture arrays, atlases or bindless textures.
4. In Unity, check that the SRP Batcher is active and read the frame debugger's stated reason for each broken batch. Setting a `MaterialPropertyBlock` removes a renderer from it.

**For overdraw**

1. View the overlay for quad overdraw. Opaque areas should average under about 2 to 3; hot spots name the culprits.
2. Draw opaque geometry front to back, and the sky last.
3. Add a depth prepass only when shading is expensive and overdraw is measured above roughly 2. It doubles vertex work, and hidden-surface removal on Apple and PowerVR GPUs makes it redundant.
4. Render smoke and other soft particles at half or quarter resolution, then upsample with depth awareness.
5. Trim sprite quads to the opaque outline. An eight-vertex polygon often removes a third or more of the empty area.
6. Collapse stacked UI layers, and disable the 3D camera when an opaque menu covers it.

## Pitfalls

- Writing depth or using `discard` in the pixel shader disables early depth rejection. Draw alpha-tested geometry after opaque, or prepass it and shade with an equal test.
- Combining everything into a giant mesh lowers the draw count and raises GPU time, because it can never be culled.
- Tiny triangles shade in 2x2 quads, so a one-pixel triangle costs four invocations. Overdraw counters by pixel miss this. The cure is LOD.
- Fully transparent pixels still cost full shading and blending. Fading an object to alpha 0 should end with it disabled.
- Reordering transparent draws for batching changes the picture.

## Verify

- Record draws, pipeline changes, CPU render-thread time, average overdraw and GPU time at three fixed cameras, before and after.
- Compare images at those cameras. Batching mistakes appear as wrong textures, tints or lightmaps on a few objects.
- Fill the screen with the worst effect at close range and measure the 95th percentile frame time on the lowest target device.
- Step through the frame in RenderDoc to confirm that merged draws contain the expected objects, and that occluded ones reject early.

## References

- [Unity: optimizing draw calls](https://docs.unity3d.com/Manual/optimizing-draw-calls.html)
- [Early fragment tests (OpenGL wiki)](https://www.khronos.org/opengl/wiki/Early_Fragment_Test)
- [High-speed, off-screen particles (GPU Gems 3)](https://developer.nvidia.com/gpugems/gpugems3/part-iv-image-effects/chapter-23-high-speed-screen-particles)
