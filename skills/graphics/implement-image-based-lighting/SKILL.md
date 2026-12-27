---
name: implement-image-based-lighting
description: Light materials from HDR environments with prefiltered specular, irradiance and a DFG table, plus local probes and specular occlusion. Use when reflections stay sharp on rough surfaces, prefiltered cubemaps show bright dots, cube face seams appear, or ambient light leaks into interiors. For the analytic light BRDF see implement-physically-based-shading.
license: MIT
metadata:
  subcategory: shading
  technologies: hlsl, glsl, cmgen, ktx
  stage: implement
  level: senior
  environment: any
  tools: cmgen, renderdoc
  outputs: prefiltered environment, irradiance data, dfg lookup, probe blending
  related: implement-physically-based-shading, implement-reflections-techniques, implement-real-time-global-illumination, compress-gltf-textures-with-ktx2
  version: '1.0'
  provenance: original
---

# Implement image-based lighting

End state: ambient diffuse and specular come from the same environment in the same units, roughness maps to the right mip, and interiors do not glow.

## Workflow

1. **Condition the HDR input.** Clamp to 65,504 before storing as half float, since infinities spread through every filtered mip. If the sun is in the image, remove it, inpaint it, and add it back as a directional light. A sun of a few pixels causes most fireflies and cannot cast a shadow from a cubemap.
2. **Compute irradiance** as 9 spherical harmonic coefficients. Store it already convolved with the cosine lobe and divided by pi, so shading is `diffuse * irradiance`, and write that convention in a comment.
3. **Prefilter specular** with GGX importance sampling, one roughness per mip. Read the source from a **mip chosen by the sample's solid angle over the texel's**, which removes bright dots at 32 to 64 samples where brute force needs thousands.
4. **Match the roughness-to-mip curve on both sides.** A linear `lod = perceptualRoughness * (mipCount - 1)` is common. Filament and Unreal use different curves, so assets baked by one tool look too sharp or blurry in another engine.
5. **Generate the DFG table**, 128 x 128, two-channel 16-bit float, indexed by `NoV` and perceptual roughness. Sample with clamp-to-edge and no mips. Wrapping gives a bright rim at grazing angles.
6. **Combine**: `specular = prefiltered * (F0 * dfg.x + dfg.y)`. The channel order and meaning vary between implementations, including Filament's multiscatter variant, so take the table and formula from one source.
7. **Occlude it.** Multiply diffuse by AO, and specular by an occlusion derived from AO, `NoV` and roughness. Unoccluded specular is what makes cavities and mouth interiors glow.
8. **Localise probes** indoors: intersect the reflection vector with the probe's proxy box and re-aim it from the capture position. Blend overlapping probes by normalised weights.

A quick bake with Filament's tool:

```bash
cmgen --format=ktx --size=256 --deploy=./ibl studio.hdr
```

## Pitfalls

- Equirectangular conventions differ in rotation and handedness. A mirrored environment is hard to notice until text or the sun is on the wrong side.
- Small mips need edge-aware filtering. Enable seamless cube sampling, and avoid mips under 4 texels per face for the roughest level.
- Block compression of HDR cubemaps with BC6H is fine for specular, but gives visible hue blocks if irradiance is sampled from it.
- Baking probes with ambient light already applied feeds light back on every rebake.

## Verify

- Place chrome, mid-rough and fully rough spheres next to a path-traced reference with the same environment. The rough sphere must match in both brightness and direction.
- Swap in a constant grey environment: every material should show uniform, predictable colour, with no direction dependence.
- Display each mip as a skybox. Look for dots, seams and brightness drift; the average should be equal at every level.
- Walk through a doorway, watching for popping as probes change.

## References

- [Real shading in Unreal Engine 4 (split sum)](https://blog.selfshadow.com/publications/s2013-shading-course/karis/s2013_pbs_epic_notes_v2.pdf)
- [Filament cmgen](https://github.com/google/filament/blob/main/tools/cmgen/README.md)
- [An efficient representation for irradiance environment maps](https://graphics.stanford.edu/papers/envmap/envmap.pdf)
