---
name: implement-clustered-forward-rendering
description: Implement clustered forward (Forward+) shading with view-space froxels, light index lists and exponential depth slicing. Use when a forward renderer slows with many point or spot lights, when lights pop off in screen-sized blocks, or when transparents and MSAA must receive the same lights as opaque geometry. For G-buffer shading see implement-deferred-rendering.
license: MIT
metadata:
  subcategory: pipelines
  technologies: hlsl, glsl, wgsl
  stage: implement
  level: senior
  environment: any
  tools: renderdoc, gpu profiler
  outputs: cluster grid, light culling compute pass, heatmap debug view
  related: implement-deferred-rendering, write-compute-shader-algorithms, implement-frustum-and-occlusion-culling, build-webgpu-renderer
  version: '1.0'
  provenance: original
---

# Implement clustered forward rendering

End state: each pixel loops only over lights that can reach its froxel, the same lists serve opaque, transparent and volumetric passes, and overflow is detected instead of dropping lights.

## Workflow

1. **Choose the grid.** 16 x 9 x 24 is a common start at 16:9. Tie XY to pixel tiles of roughly 64 to 120 pixels if resolution varies.
2. **Slice depth exponentially.** With view depth `z`, near `n`, far `f` and `S` slices:

   ```text
   slice = floor(log(z) * S / log(f/n) - S * log(n) / log(f/n))
   ```

   Precompute both constants. With a near plane of 0.1 m most slices land within the first few metres, so set the clustering near distance to something like 3 to 5 m and give everything closer to slice 0.
3. **Build cluster bounds in view space** as AABBs. They depend only on projection and resolution, so rebuild on change rather than every frame.
4. **Cull in compute.** Test each light's view-space sphere against each AABB. For spotlights, add a cone against bounding-sphere test; sphere tests alone make a narrow spot cost as much as a point light.
5. **Write compact lists**: a global index buffer advanced by an atomic counter, and `(offset, count)` per cluster. Alternatively use a bitmask per cluster with one bit per light, which removes the allocation and suits up to a few hundred lights.
6. **Run a depth prepass** for opaque geometry. The lighting loop is expensive, and overdraw multiplies it.
7. **Look up in the pixel shader** using `SV_Position.xy` and linear view depth, and loop.
8. **Handle overflow.** Clamp the write, raise a flag in a readback buffer, and log the peak count.

## Pitfalls

- `SV_Position.w` holds view depth in D3D and `1/w` in Vulkan's `gl_FragCoord.w`. Copying the lookup across APIs selects slice 0 or the last slice everywhere. DXC's `-fvk-use-dx-position-w` restores the D3D meaning in SPIR-V.
- Different logic in the C++ grid constants and the shader gives light seams exactly on cluster boundaries. Share one header.
- AABBs around far froxels are much larger than the froxels, so distant lights are heavily over-included. That is a performance limit, not a correctness bug.
- A light range that is not enforced in the falloff leaves a visible edge at the cull radius. Window the attenuation to zero at that distance.
- Under dynamic resolution, tile size in pixels changes. Derive it from the current render size, not the output size.
- Shadowed lights need their shadow atlas index in the light record. Sampling a shadow map chosen by a non-uniform index needs the matching qualifier.

## Verify

- Overlay a heat map of lights per cluster. Peaks should follow the lights, and moving a light must change only nearby clusters.
- Compare against a brute-force shader that loops over all lights. The images must be identical within rounding, so diff them automatically in a test scene.
- Sweep a light through the camera's near plane and to the far slice, looking for blocks turning on or off.
- Plot GPU time for 10, 100 and 1,000 lights of fixed density. Shading should stay roughly flat while the culling dispatch grows.

## References

- [Clustered deferred and forward shading (Olsson et al.)](https://www.cse.chalmers.se/~uffe/clustered_shading_preprint.pdf)
- [A primer on efficient rendering algorithms and clustered shading](https://www.aortiz.me/2018/12/21/CG.html)
