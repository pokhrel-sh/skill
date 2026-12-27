---
name: implement-reflections-techniques
description: Choose and combine planar, probe, screen-space and ray-traced reflections into one fallback chain without double-counted energy or visible seams. Use when reflections vanish at screen edges, puddles reflect the wrong thing, characters leave streaks in mirrors, rough floors sparkle, or reflections smear when the camera moves.
license: MIT
metadata:
  subcategory: lighting
  technologies: hlsl, glsl, dxr, vulkan ray tracing
  stage: implement
  level: senior
  environment: any
  tools: renderdoc, gpu profiler
  outputs: reflection fallback chain, trace and denoise passes, debug views
  related: implement-image-based-lighting, implement-hardware-ray-tracing, implement-real-time-global-illumination, implement-temporal-antialiasing
  version: '1.0'
  provenance: original
---

# Implement reflection techniques

End state: each glossy pixel gets reflected light from exactly one weighted chain, with sources chosen by roughness and hit confidence, and transitions that players do not see.

## Decisions

| Technique | Choose when | Known failure |
|---|---|---|
| Planar | One or two flat mirrors or water planes | Renders the scene again per plane |
| Local probes | Everything rough, and as the last fallback | Static content, parallax errors |
| Screen space | Contact detail on wet floors | Offscreen and back-facing content is absent |
| Ray traced | Curved mirrors, glass, offscreen objects | Cost, noise, simplified hit shading |

Above a perceptual roughness of about 0.6 the lobe is so wide that probes or diffuse GI data are usually indistinguishable. Set the cutoff by comparing images, since it decides how many pixels are traced.

## Workflow

1. **Structure it as replacement.** Compute reflected radiance as `lerp(probe, traced, confidence)`, then multiply once by the environment BRDF. Adding screen-space results over probe specular doubles energy.
2. **Trace in screen space over a hierarchical depth pyramid.** Refine at the hit, and reject hits where the ray passes further behind the surface than an assumed thickness.
3. **Fade confidence** near screen borders, for rays pointing back at the camera, and where the hit normal faces away from the ray.
4. **Read lit colour from the previous frame**, reprojected at the **hit point**, not at the reflecting pixel.
5. **Importance-sample the visible-normal GGX distribution** with one ray per pixel or fewer, then reuse neighbours' rays weighted by the local BRDF.
6. **Denoise with the right motion.** Reflected images move with the virtual hit point behind the surface. Reprojecting with surface motion vectors causes the smear on smooth floors. Blend from virtual to surface motion as roughness rises.
7. **Trace missing pixels in hardware** only where screen-space confidence is low. Shade hits with a simplified material and a mip chosen by ray cone.
8. **Clip planar views** with an oblique near plane at the mirror, or submerged geometry shows in the water. Flip winding because the view is mirrored.

## Pitfalls

- First-person weapons and UI in the colour buffer get reflected in the floor. Exclude them from the source.
- Bright sub-pixel highlights in the source become blinking dots. Prefilter or clamp the colour before tracing, not after.
- Reflected emissive and sky must use the same exposure as the source frame. Auto-exposure changes give flicker unless you rescale by the exposure ratio.
- Skinned characters absent from the acceleration structure show as holes in mirrors, while everything else looks right.

## Verify

- Show the chain as colours: screen-space, ray-traced, probe. Boundaries between them must be invisible in the shaded image.
- Compare a still view with an offline path-traced render at roughness 0, 0.2, 0.4 and 0.6.
- Pan over a wet floor with a moving character and record it. Look for streaks, border fade and lag after stopping.
- Turn off all sources but one in turn and confirm that energy does not rise when several are enabled.

## References

- [FidelityFX stochastic screen-space reflections](https://gpuopen.com/fidelityfx-sssr/)
- [Stochastic screen-space reflections (SIGGRAPH 2015)](https://advances.realtimerendering.com/s2015/)
- [Sampling the GGX distribution of visible normals](https://jcgt.org/published/0007/04/01/)
