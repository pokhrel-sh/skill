---
name: author-pbr-materials
description: Create metallic-roughness materials with physically plausible values, correct colour spaces and the channel packing each engine expects. Use when metal looks like grey plastic, a material looks right in one renderer and wrong in another, everything is too shiny or chalky, or procedural Blender materials arrive white in the engine. Not for shader code; see implement-physically-based-shading.
license: MIT
metadata:
  subcategory: surfaces
  technologies: gltf, blender, unity, unreal
  stage: implement
  level: mid
  environment: any
  tools: blender, texture painter
  outputs: texture set, channel packing map, sphere and asset renders
  related: implement-physically-based-shading, manage-color-in-rendering, fix-normal-map-problems, set-up-lookdev-turntables, compress-gltf-textures-with-ktx2
  version: '1.0'
  provenance: original
---

# Author PBR materials

The material is right when it stays plausible in every lighting setup, not when it matches one hero render.

## Workflow

1. **Classify each surface as metal or not.** Metallic is 0 or 1; intermediate values are for anti-aliased edges. Rust, paint, dust and oxide on metal are non-metals with their own colour.
2. **Set base colour without lighting in it.** Remove shadows, highlights and ambient occlusion from photo sources. Keep non-metals within roughly 30-240 in 8-bit sRGB; charcoal is near 50 and fresh snow near 240. Bare metals run from about 180 to 255, with colour for gold and copper.
3. **Leave dielectric specular alone.** Index of refraction 1.5 gives 4% reflectance, which fits most plastic, stone, wood and paint. Change it for water, gemstones or skin, not to fix dullness.
4. **Spend the effort on roughness.** It carries wear, touch, moisture and dust. Give it variation at two scales: broad handling patterns and fine texture.
5. **Assign colour spaces.** Base colour and emissive are sRGB. Roughness, metallic, occlusion, normal and height are Non-Color.
6. **Pack for the target.**

   | Target | R | G | B | A |
   |---|---|---|---|---|
   | glTF | occlusion | roughness | metallic | - |
   | Unity HDRP mask map | metallic | occlusion | detail mask | smoothness |
   | Unity URP Lit metallic map | metallic | - | - | smoothness |
   | Unreal, by common convention | occlusion | roughness | metallic | - |

   Smoothness is 1 minus roughness. Forgetting to invert makes wet things dry and dry things wet.
7. **Bake procedural nodes before export.** The glTF exporter reads factors and image textures plugged into Principled BSDF. A Noise Texture on Base Color exports with no error and no colour, and the asset arrives white.

## Pitfalls

- **Metal needs something to reflect.** A gold sphere under a plain grey background looks like plastic whatever its values. Test under an HDR environment first.
- **AgX or Filmic view transforms desaturate the preview.** Colour matched under AgX will not match a viewer using another tone mapper. Compare with Khronos PBR Neutral or Standard.
- **Metallic painted at 0.5** produces a material that exists nowhere and shows as dark fringes.
- **Occlusion multiplied into base colour** darkens the asset under direct light. Ship it in its own channel.
- **Roughness of exactly 0** creates pinpoint highlights that flicker. Even polished chrome has a little.
- **Real-world scale of the texture** changes the material's identity: leather grain at 5x size reads as rubber.

## Verify

- Render a sphere and the asset under three environments: overcast, a small hard sun, and an interior. Rotate the environment, not only the camera.
- Put a measured reference next to it, such as a mid-grey (0.18 linear) sphere and a chrome sphere.
- View base colour alone, unlit. No shadow, highlight or directional gradient is visible.
- Look at the asset at a grazing angle. Rough surfaces brighten slightly; if the rim glows, roughness is probably in sRGB.

## References

- [glTF 2.0 materials](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#materials)
- [Filament material and lighting guide](https://google.github.io/filament/Filament.md.html)
- [Measured material values](https://physicallybased.info/)
- [Khronos PBR Neutral tone mapper](https://github.com/KhronosGroup/ToneMapping/tree/main/PBR_Neutral)
