---
name: integrate-temporal-upscalers
description: Integrate DLSS, FSR, XeSS or MetalFX with correct jitter, motion vectors, mip bias, exposure and reactive masks. Use when an upscaled image ghosts, shakes, looks soft in textures, smears particles, or flickers after a camera cut, or when adding quality modes and frame generation to an engine. For a home-grown resolve see implement-temporal-antialiasing.
license: MIT
metadata:
  subcategory: image-quality
  technologies: dlss, fsr, xess, metalfx, direct3d 12, vulkan
  stage: implement
  level: senior
  environment: any
  tools: renderdoc, vendor debug overlays
  outputs: upscaler abstraction, input checklist, debug views, quality modes
  related: implement-temporal-antialiasing, implement-post-processing-stack, build-metal-renderer, profile-gpu-frames
  version: '1.0'
  provenance: original
---

# Integrate temporal upscalers

End state: one input contract feeds every vendor's upscaler, each input has been checked visually, and native, upscaled and reference images are comparable on demand.

## Discover

- Read the programming guide shipped with the exact SDK version you link. Flags, presets and default models change between releases.
- List materials and effects without motion vectors: scrolling UVs, vertex animation, particles, animated screens, reflections. These are where artefacts will be.

## Workflow

1. **Define one input struct**: colour, depth, motion vectors, exposure, jitter in pixels, frame time, render and output size, reset flag, optional reactive mask. Convert to each vendor's sign and scale in its own adapter.
2. **Lengthen the jitter sequence** with the scaling ratio: `phases = ceil(8 * (output / render)^2)`. That is 18 at 1.5x and 32 at 2x. Keeping TAA's 8 samples leaves detail unresolved.
3. **Apply the vendor's mip bias**, and update samplers when the mode changes:

   | SDK | Bias | At 2x |
   |---|---|---|
   | DLSS, FSR 3.1 | `log2(render / output) - 1` | -2.0 |
   | XeSS | `log2(render / output)` | -1.0 |

   Exempt high-frequency textures such as tickers, screens and fine grids, where the bias causes moire.
4. **Provide unjittered motion vectors**, declaring whether they are at render or output resolution and what one unit means.
5. **Pass scene-linear colour** before tone mapping, plus the exposure used later. If you pre-expose, pass that value too.
6. **Fill the reactive mask** for alpha-blended effects, in FSR using roughly their alpha. For surfaces with animated textures or ray-traced reflections use the transparency and composition mask instead.
7. **Set the reset flag** for cuts, teleports and the first frame after loading.
8. **Move output-resolution work after the upscaler**: bloom, tone mapping, grain, UI.
9. **Add frame generation last**, with UI in its own target, and pair it with the vendor's latency reduction.

## Pitfalls

- Wrong jitter sign looks almost right: still images are soft or tremble by one pixel. Try all four sign combinations on a static scene; exactly one is sharp.
- An engine-wide mip bias clamp silently cancels the setting.
- Dynamic resolution that recreates the context on each change stalls and loses history. Create it for the maximum size and pass the current size per frame.
- Screen-space passes with radii in pixels change look with the quality mode.
- Judging frame rate alone is misleading when generated frames are included. Report base frame time and latency separately.

## Verify

- Overlay motion vectors and warp the previous frame with them. Residue on moving objects shows missing vectors.
- Compare a static view after 64 frames with a supersampled reference, for each vendor and mode.
- Use a fixed set of torture clips: fence pan, sparks over dark ground, character strafing past a bright wall, scrolling sign, camera cut.
- Check the selected mip level in a debug view: upscaled output should show the same mips as native.

## References

- [FSR 3 upscaler documentation](https://github.com/GPUOpen-LibrariesAndSDKs/FidelityFX-SDK/blob/v1.1.4/docs/techniques/super-resolution-upscaler.md)
- [DLSS programming guide](https://github.com/NVIDIA/DLSS/blob/main/doc/DLSS_Programming_Guide_Release.pdf)
- [XeSS super resolution developer guide](https://github.com/intel/xess/blob/main/doc/xess_sr_developer_guide_english.md)
- [MetalFX temporal scaler](https://developer.apple.com/documentation/metalfx/mtlfxtemporalscaler)
