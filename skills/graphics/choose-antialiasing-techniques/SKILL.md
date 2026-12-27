---
name: choose-antialiasing-techniques
description: Decide between MSAA, FXAA, SMAA, TAA, temporal upscalers and supersampling from the renderer type, the kind of aliasing and the motion tolerance. Use when edges look jagged, foliage or specular highlights sparkle, players complain about blur, or VR and mobile need a different answer from desktop. For building TAA itself see implement-temporal-antialiasing.
license: MIT
metadata:
  subcategory: image-quality
  technologies: any
  stage: design
  level: mid
  environment: any
  tools: renderdoc, image comparison
  outputs: aliasing diagnosis, technique decision, comparison captures
  related: implement-temporal-antialiasing, integrate-temporal-upscalers, hold-xr-frame-rate-and-comfort, optimize-for-tile-based-mobile-gpus, implement-physically-based-shading
  version: '1.0'
  provenance: original
---

# Choose antialiasing techniques

End state: the kind of aliasing is named, removed at its source where possible, and the remaining edges are handled by a method that fits the renderer and its players.

## Discover

Classify what shimmers, on a paused and then a moving camera:

| Test | Aliasing type | What can fix it |
|---|---|---|
| Unlit white materials still show stairs | Geometric edges | Any technique |
| Only textured surfaces crawl | Texture minification | Mipmaps, anisotropic filtering, removing a negative mip bias |
| Highlights blink on bumpy surfaces | Specular | Normal variance to roughness; more samples only soften it |
| Leaves and fences break up | Alpha test | Alpha to coverage, coverage-preserving mips |
| Wires vanish and return | Sub-pixel geometry | Minimum width with alpha fade, or temporal methods |

## Decisions

- **Forward renderer, VR or tile-based mobile GPU**: 4x MSAA. On tile hardware the samples can stay in tile memory, and VR users notice temporal blur on every head turn.
- **Deferred renderer with many screen-space effects**: TAA or a temporal upscaler, since those effects need temporal accumulation anyway.
- **GPU supports a vendor upscaler and frame time allows**: run it at native resolution. It generally keeps more detail than a hand-written TAA, but it needs the same inputs.
- **Pixel art, 2D or strategy maps with little motion**: SMAA 1x, or none.
- **Low-end fallback**: FXAA, one pass and no history.
- **Screenshots and cinematics**: supersampling with accumulated jitter.

Always offer players a choice, including a non-temporal option if the content survives it.

## Workflow

1. **Fix sources first**: mip chains, anisotropy at 8x or more on ground textures, specular variance, LOD that keeps triangles above a pixel or two.
2. **Prototype two candidates** in the real scene with a scripted camera path, not a test cube.
3. **Place it correctly.** FXAA and SMAA detect edges on perceptual luma, so they run after tone mapping on gamma-encoded colour and before UI and film grain.
4. **Resolve MSAA in a tone-mapped space** for HDR targets. A linear average with a light source gives stair steps, because one bright sample saturates the pixel.
5. **Budget it** at the output resolution, including the memory: 4x MSAA of a 4K `RGBA16F` target with depth is about 400 MB when it is not kept in tile memory.

## Pitfalls

- MSAA shades once per pixel, so it does nothing for highlights or for shader-made edges.
- Interpolants evaluated at the pixel centre can fall outside the triangle on MSAA edges, giving bright pixels. Mark them `centroid`, or fix the shader's domain.
- Combining TAA with strong FXAA blurs twice.
- Judging from compressed video or a downscaled screenshot hides the difference. Compare unscaled crops.

## Verify

- Show 400% crops of the same still and of a moving frame, beside a 64-sample supersampled reference.
- Record flicker as the mean absolute difference between consecutive frames of a slow pan, and compare candidates on that number and on the captures.
- Have people who did not build it pick in a blind comparison, on a monitor at normal distance and on a television or handset if those ship.

## References

- [SMAA: enhanced subpixel morphological antialiasing](https://www.iryoku.com/smaa/)
- [A quick overview of MSAA](https://therealmjp.github.io/posts/msaa-overview/)
- [Vulkan MSAA sample](https://docs.vulkan.org/samples/latest/samples/performance/msaa/README.html)
