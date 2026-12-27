---
name: implement-screen-space-ambient-occlusion
description: Implement ground-truth style screen-space ambient occlusion with correct units, denoising and application to indirect light only. Use when AO gives dark halos around characters, darkens sunlit surfaces, shimmers with noise, changes strength with resolution, or needs to fit a budget. For bounced light see implement-real-time-global-illumination.
license: MIT
metadata:
  subcategory: lighting
  technologies: hlsl, glsl, compute shaders
  stage: implement
  level: mid
  environment: any
  tools: renderdoc, gpu profiler
  outputs: ao pass, denoiser, reference comparison
  related: implement-real-time-global-illumination, implement-temporal-antialiasing, implement-image-based-lighting, profile-gpu-frames
  version: '1.0'
  provenance: original
---

# Implement screen-space ambient occlusion

End state: contact and crevice darkening that approximates a ray-traced reference, affects only indirect light, and holds steady in motion.

## Decisions

- **GTAO** is the default. It integrates horizon angles analytically and has a published reference implementation, XeGTAO, at 9 to 27 samples per pixel.
- Hemisphere SSAO remains useful on hardware without compute.
- With ray tracing available, one short ray per pixel plus the denoiser you already have replaces it, and has no screen-edge failures.

## Workflow

1. **Prepare depth.** Convert to linear view depth and build a small mip chain with a depth-aware filter. Far samples read higher mips, which keeps the texture cache effective when the radius is large on screen.
2. **Provide view-space normals** from the G-buffer or prepass. Reconstructing from depth breaks at silhouettes; if unavoidable, take the smaller of the left/right and up/down differences.
3. **Set the radius in world units**, starting near 0.5 m, and project it per pixel. Clamp the screen radius at both ends so close objects do not thrash the cache and distant ones do not collapse to one texel.
4. **Fade by distance** within the radius. Without a falloff, a character in front of a far wall casts the classic halo.
5. **Distribute noise for your filter**: spatial pattern plus a per-frame rotation when temporal accumulation follows, spatial only otherwise. A temporal pattern without temporal filtering boils.
6. **Denoise** with a small bilateral filter whose edges come from depth differences, then let temporal antialiasing finish it.
7. **Apply it to indirect diffuse**, and to indirect specular through a specular occlusion term. For bright surfaces apply a coloured multi-bounce curve, since plain AO over-darkens white walls.

## Pitfalls

- Multiplying the final image darkens direct sunlight and emissive surfaces. It is the most common integration error.
- AO baked in textures, lightmaps and screen space multiplies three times. Combine large- and small-scale terms with `min`.
- Reversed-Z buffers passed to a linearisation formula for standard Z produce AO that looks almost right near the camera and wrong further away.
- Occluders beyond the screen edge vanish, so darkness slides as the camera pans. Fade at borders or render a guard band.
- Half-resolution AO needs depth-aware upsampling. Plain bilinear leaves bright outlines around foreground objects.
- First-person weapons occlude the world behind them. Mask them out or reject them by depth range.
- Thin objects such as wires are treated as infinitely thick, so add a thickness heuristic.

## Verify

- View the AO buffer alone on a white-material scene and compare with an offline path tracer using the same maximum ray distance.
- Disable the denoiser to view raw noise, then enable stages one at a time. Each should remove noise without moving edges.
- Pan and rotate past a foreground character, checking for trails and halos in a recording.
- Render at 1080p and 4K. Darkening should cover the same world distance in both.
- Record GPU time at the worst camera, which is close to geometry, where the screen radius is largest.

## References

- [XeGTAO reference implementation](https://github.com/GameTechDev/XeGTAO)
- [Practical real-time strategies for accurate indirect occlusion](https://www.activision.com/cdn/research/Practical_Real_Time_Strategies_for_Accurate_Indirect_Occlusion_NEW%20VERSION_COLOR.pdf)
