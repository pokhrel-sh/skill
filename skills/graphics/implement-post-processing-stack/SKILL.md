---
name: implement-post-processing-stack
description: Order, merge and tune post effects such as depth of field, motion blur, bloom, grading, sharpening and dithering so they compose correctly at any resolution. Use when bloom flickers or changes size with resolution, gradients band, the grading LUT tints greys, UI gets blurred, or post costs too many milliseconds. For the display curve see implement-hdr-and-tone-mapping.
license: MIT
metadata:
  subcategory: image-quality
  technologies: hlsl, glsl, compute shaders
  stage: implement
  level: mid
  environment: any
  tools: renderdoc, gpu profiler
  outputs: ordered effect chain, merged final pass, per-effect toggles
  related: implement-hdr-and-tone-mapping, implement-temporal-antialiasing, integrate-temporal-upscalers, build-render-graphs, add-juice-and-feedback
  version: '1.0'
  provenance: original
---

# Implement a post-processing stack

End state: a fixed, documented effect order in which each pass receives the colour space it expects, looks the same at every output resolution, and can be switched off alone.

## Workflow

1. **Adopt this order** and deviate only for a stated reason:

   | Step | Space |
   |---|---|
   | Opaque lighting, reflections, fog, transparents | linear HDR, render resolution |
   | Depth of field | linear HDR, before or after the upscale (see Decisions) |
   | Temporal antialiasing or upscaler | linear HDR |
   | Motion blur, then bloom | linear HDR, output resolution |
   | Exposure, tone curve, grading LUT | HDR to display |
   | Sharpening | display-encoded |
   | Vignette, grain, dither | display-encoded, last |
   | UI | after everything |

2. **Build bloom as a mip chain**: downsample with a 13-tap filter, upsample with a 3x3 tent and accumulate. On the **first** downsample only, weight samples by `1 / (1 + luma)`, which stops single bright pixels from flickering.
3. **Skip the brightness threshold.** Blend a few percent of the blurred result by interpolation. Thresholds make bloom pop on and off as surfaces cross the value.
4. **Express radii as a fraction of screen height**, never in pixels. Choose the number of bloom mips from resolution too, or 4K bloom looks half as wide as 1080p.
5. **Sample 3D LUTs at texel centres**: `uv = color * (N - 1) / N + 0.5 / N`. Without the correction blacks and whites are clipped slightly. Use a log-encoded input for HDR.
6. **Merge the final steps** (exposure, curve, LUT, vignette, grain, dither) into one compute or full-screen pass. Each separate pass rereads and rewrites the whole target.
7. **Dither before quantising** to 8 bits with triangular noise of about one step's amplitude, changing per frame.

## Decisions

- Depth of field before the upscaler is cheaper and hides noise through accumulation, but smears moving bokeh. After it, edges are crisp at several times the cost.
- Half-resolution blur is acceptable for large radii. Upsample with depth weights so sharp foreground edges do not bleed.

## Pitfalls

- NaN or infinity in the input turns into a full-screen black flash through the bloom chain. Sanitise it at the first downsample and log the source.
- Motion blur using the same velocity target that was dilated for antialiasing gives thick halos.
- Grain before sharpening is amplified, and grain before video encoding costs bitrate.
- Bilinear downsampling with offsets half a texel wrong shifts bloom diagonally with every level.
- A neutral LUT that is not exactly neutral hides in the chain. Test it.

## Verify

- With all effects disabled, the output equals the plain tone-mapped image bit for bit.
- Load an identity LUT; the difference from no LUT stays within one 8-bit step.
- Capture at 1080p, 1440p and 4K and downscale to the same size. Bloom and blur widths match.
- Pan slowly over a distant bright sub-pixel light and check the recording for pulsing.
- Inspect each stage in RenderDoc with the range controls, and time every pass at the largest supported resolution.

## References

- [Next generation post processing in Call of Duty: Advanced Warfare](https://www.iryoku.com/next-generation-post-processing-in-call-of-duty-advanced-warfare/)
- [Physically based bloom](https://learnopengl.com/Guest-Articles/2022/Phys.-Based-Bloom)
- [Using lookup tables to accelerate color transformations (GPU Gems 2)](https://developer.nvidia.com/gpugems/gpugems2/part-iii-high-quality-rendering/chapter-24-using-lookup-tables-accelerate-color)
