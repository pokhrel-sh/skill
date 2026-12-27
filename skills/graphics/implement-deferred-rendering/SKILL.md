---
name: implement-deferred-rendering
description: Implement a deferred renderer with a compact G-buffer, reconstructed position, correct light culling and a plan for transparency, MSAA and decals. Use when many dynamic lights hit opaque geometry, when normals show banding on glossy surfaces, or when a G-buffer pass is bandwidth-bound at 4K. For forward shading with many lights see implement-clustered-forward-rendering.
license: MIT
metadata:
  subcategory: pipelines
  technologies: hlsl, glsl, vulkan, direct3d 12
  stage: implement
  level: senior
  environment: any
  tools: renderdoc, gpu profiler
  outputs: g-buffer layout, lighting pass, debug views
  related: implement-clustered-forward-rendering, implement-physically-based-shading, build-render-graphs, optimize-for-tile-based-mobile-gpus
  version: '1.0'
  provenance: original
---

# Implement deferred rendering

End state: geometry writes a G-buffer within a stated byte budget, lighting runs once per visible pixel, and every channel can be shown on screen.

## Decisions

Choose deferred when overdraw with expensive materials, or screen-space effects that need normals and roughness, justify the bandwidth. Prefer clustered forward when you need hardware MSAA, many different shading models, or ship on tile-based phones without framebuffer fetch.

## Workflow

1. **Set the budget first.** At 3840x2160, each 4 bytes per pixel is 33 MB per full write. A starting layout of 12 bytes plus depth:

   | Target | Format | Contents |
   |---|---|---|
   | 0 | `R8G8B8A8_SRGB` | base colour, material flags in alpha (alpha stays linear) |
   | 1 | `R10G10B10A2_UNORM` | octahedral normal in RG, roughness in B, shading model in A |
   | 2 | `R8G8B8A8_UNORM` | metalness, baked AO, specular, spare |
   | Lighting | `R11G11B10_FLOAT` | emissive written directly here |

2. **Reconstruct position from depth** with the inverse view-projection. Do not store it. Use reversed Z in a 32-bit float buffer, or distant reconstruction will wobble.
3. **Encode normals octahedrally** in world or view space, at 10 bits per component or more. 8-bit normals band visibly under low roughness.
4. **Cull lights in a compute pass** against tiles or clusters, and shade in the same or a following dispatch. Light-volume rasterisation remains reasonable below a few dozen lights.
5. **If you do draw volumes**, render back faces with a greater-equal depth test (less-equal under reversed Z) so the light still works when the camera is inside.
6. **Classify tiles by shading model** and dispatch each with its own indirect arguments, so simple pixels do not pay for clear coat or hair.
7. **Shade transparents forward** with the same light lists and the same BRDF include file.
8. **Project decals before lighting.** Blending into packed normals is wrong for octahedral data, so use a separate decal buffer read by the material pass, or decode, blend and re-encode in compute.

## Pitfalls

- Stencil or material ID in a channel that gets blended by decals corrupts whole shading models. Set the write mask.
- `R11G11B10_FLOAT` has no sign and only 6 or 5 mantissa bits. It bands in slow gradients and cannot hold negative values from ringing filters.
- Tile culling from min and max depth fails at depth discontinuities: a tile with foreground and sky accepts every light between them. Clustered slices fix this.
- Sampling the G-buffer with a filtered sampler mixes neighbouring materials at edges. Use integer loads.
- Per-sample MSAA lighting requires an edge mask. Resolving a G-buffer averages normals and gives fringes.

## Verify

- Build a debug view per channel, and check in RenderDoc that decoded normals have length 1 and roughness is not inverted or squared twice.
- Render one opaque scene through both the deferred and forward paths. The difference image should be near black except at quantisation level.
- Fly the camera through a light's boundary while watching for popping.
- Time the G-buffer and lighting passes separately at the target resolution, then remove one target to see how much of the pass is bandwidth.

## References

- [A survey of efficient representations for unit vectors](https://jcgt.org/published/0003/02/01/)
- [Reconstructing position from depth](https://therealmjp.github.io/posts/position-from-depth-3/)
- [Google Filament documentation](https://google.github.io/filament/Filament.md.html)
