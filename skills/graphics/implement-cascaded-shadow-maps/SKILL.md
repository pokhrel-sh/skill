---
name: implement-cascaded-shadow-maps
description: Implement stable cascaded shadow maps for a directional light, covering split placement, texel snapping, caster range, filtering and cascade blending. Use when sun shadows shimmer as the camera moves, turn blocky near the player, vanish at a distance line, or miss casters behind the camera. For acne, peter-panning and leaks see fix-shadow-artifacts.
license: MIT
metadata:
  subcategory: lighting
  technologies: hlsl, glsl, direct3d 12, vulkan
  stage: implement
  level: senior
  environment: any
  tools: renderdoc, gpu profiler
  outputs: cascade setup code, shadow pass, sampling shader, cascade debug view
  related: fix-shadow-artifacts, implement-frustum-and-occlusion-culling, implement-terrain-rendering, profile-gpu-frames
  version: '1.0'
  provenance: original
---

# Implement cascaded shadow maps

End state: shadows from near to the maximum distance have roughly even screen-space texel size, do not crawl when the camera moves or turns, and fit the shadow pass budget.

## Workflow

1. **Set the shadow distance and cascade count** from gameplay. Three or four cascades of 2048 are typical, starting with a 150 m range. Reducing the maximum distance improves quality more than adding resolution.
2. **Place splits** by blending logarithmic and uniform schemes: `d = lambda * log + (1 - lambda) * uniform`, starting at lambda 0.7. Measure the near distance from the closest thing that receives shadows, not a 5 cm near plane, or the log term wastes cascade 0.
3. **Fit a sphere, not a box**, around each frustum slice. Its radius does not change with camera rotation, which stops edges crawling when turning. Round the radius up to a fixed step to absorb float noise.
4. **Snap the origin to texels.** Transform the sphere centre by the light rotation, then floor x and y to multiples of `2 * radius / resolution`. Snapping without a constant radius does not work, because texel size itself then changes.
5. **Extend the depth range toward the light** so casters outside the slice still render. Either enlarge the near side to the scene bounds or clamp depth: `DepthClipEnable = FALSE` in D3D, `depthClampEnable` in Vulkan. Clamping keeps depth precision tight.
6. **Cull casters per cascade** with the slice volume extruded toward the light. For later cascades, skip objects smaller than a couple of texels.
7. **Pick the cascade in the shader** as the first whose projected position lies inside with a margin for the filter kernel. This uses finer maps longer than comparing view depth.
8. **Blend** over the last 10% or so of each cascade, or dither between the two when temporal filtering is present. Fade out the final one.
9. **Filter** with a hardware comparison sampler. A 3x3 tent of bilinear comparisons is a sensible first quality tier. Scale the kernel by cascade so softness stays constant in metres.

## Pitfalls

- Bias tuned for cascade 0 is wrong for the rest. Express it in texels and multiply by each cascade's texel size.
- Implicit derivatives jump where the cascade index changes and give a one-pixel line. Use level-zero sampling, such as `SampleCmpLevelZero`.
- Caching far cascades over several frames needs the matrix from the frame that was rendered. Using the current one makes distant shadows swim.
- Large flat casters clamped to the near plane can interpolate depth wrongly across the triangle. Tessellate them or extend the range instead.
- A sun that moves continuously makes all edges crawl despite snapping. Advance its direction in steps.

## Verify

- Tint each cascade and check overlap, coverage and where the player stands.
- Move and rotate slowly over a high-contrast shadow edge and record it. Edges remain fixed to the ground.
- View each shadow map in RenderDoc: casters fill the map, and those behind the camera are present.
- Compare one viewpoint with ray-traced or 8192-resolution shadows as a reference image.
- Record per-cascade draw counts and GPU time. The farthest should not dominate.

## References

- [Cascaded shadow maps (Microsoft)](https://learn.microsoft.com/en-us/windows/win32/dxtecharts/cascaded-shadow-maps)
- [A sampling of shadow techniques](https://therealmjp.github.io/posts/shadow-maps/)
