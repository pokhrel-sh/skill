---
name: implement-physically-based-shading
description: Implement a metallic-roughness GGX material model whose energy, units and parameter remapping are correct and match reference renderers. Use when materials look plastic, chalky or too dark, when smooth surfaces produce black or white pixels, or when a glTF asset looks different from the Khronos sample viewer. For environment lighting see implement-image-based-lighting.
license: MIT
metadata:
  subcategory: shading
  technologies: hlsl, glsl, wgsl, gltf
  stage: implement
  level: mid
  environment: any
  tools: renderdoc, gltf sample viewer
  outputs: brdf shader library, material test scene, reference comparison
  related: implement-image-based-lighting, author-pbr-materials, manage-color-in-rendering, write-debuggable-shaders
  version: '1.0'
  provenance: original
---

# Implement physically based shading

End state: one shared BRDF include used by every pass, validated in a furnace and against a reference viewer, with no NaN at any parameter value.

## Discover

- Search for every `pow(`, `roughness *` and `/ PI` in shader code. Most mismatches are a remap or a factor of pi applied in two places or none.
- Check texture formats: base colour and emissive are sRGB; metalness, roughness, normal and occlusion are linear. In glTF, roughness is in **green** and metalness in **blue**.

## Workflow

1. **Name the two roughness values differently.** `alpha = perceptualRoughness * perceptualRoughness`, and GGX takes `alpha`. Code calling both "roughness" ends up squaring twice, which makes everything look wet.
2. **Implement the specular lobe** as GGX distribution times height-correlated Smith **visibility**, times Schlick Fresnel. The visibility form already contains `1 / (4 NoL NoV)`. Dividing again darkens the highlight away from the centre.
3. **Derive colours**: `F0 = lerp(0.04, baseColor, metallic)` and `diffuse = baseColor * (1 - metallic)`. The 0.04 corresponds to an index of refraction of 1.5.
4. **Fix the unit convention.** With radiometric lights the Lambert term is `diffuse / PI`. Engines that drop the division have folded pi into light intensity, so specular must then be multiplied by pi to keep the balance.
5. **Clamp for precision**: perceptual roughness no lower than 0.045 with 32-bit floats and 0.089 with 16-bit floats, and `NoV = abs(dot(N, V)) + 1e-5`.
6. **Compensate multiple scattering.** Single-scatter GGX loses energy as roughness rises, so rough gold turns brown. Scale specular by `1 + F0 * (1 / dfg.y - 1)` using the DFG table from image-based lighting.
7. **Widen roughness from normal variation** when normal maps minify, using screen-space normal derivatives or a variance baked in the mip chain. This removes sparkle that temporal filtering cannot.

## Pitfalls

- Normalising an interpolated tangent frame inconsistently with the baker gives seams. MikkTSpace expects the bitangent computed per pixel, from unnormalised interpolated vectors.
- Normal map green direction differs between tools: glTF and OpenGL are Y up, DirectX style is Y down. Bumps that read as dents are the symptom.
- Occlusion maps belong on ambient light only.
- Metalness between 0 and 1 should be limited to texel transitions, such as the edge of dirt or rust.
- Half-precision `NoH` near 1 destroys the highlight on phones. Compute `1 - NoH^2` from `cross(N, H)`.

## Verify

- **White furnace**: a white metal sphere in uniform white light must vanish into the background at every roughness once compensation is on. A visible dark disc is lost energy; a bright one means gain.
- Render the MetalRoughSpheres sample asset next to the Khronos glTF Sample Viewer with the same HDR environment and tone mapping disabled, and view the difference.
- Sweep roughness and metalness from 0 to 1 at grazing angles under a NaN and infinity overlay.
- Check a dielectric head-on: reflected energy should be about 4% of the source.

## References

- [glTF 2.0 appendix B: BRDF implementation](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#appendix-b-brdf-implementation)
- [Physically based rendering in Filament](https://google.github.io/filament/Filament.md.html)
- [Khronos glTF Sample Viewer](https://github.com/KhronosGroup/glTF-Sample-Viewer)
