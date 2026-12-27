---
name: manage-color-in-rendering
description: Keep color correct through a renderer by tagging inputs, working in one linear space and encoding exactly once at output. Use when everything looks too dark or washed out, colors differ from the art tool, alpha edges show dark fringes, or teams mix sRGB, Display P3, Rec. 2020 and ACEScg assets. For display curves and HDR output see implement-hdr-and-tone-mapping.
license: MIT
metadata:
  subcategory: image-quality
  technologies: hlsl, glsl, opencolorio, ktx
  stage: implement
  level: mid
  environment: any
  tools: renderdoc, color picker
  outputs: color space policy, texture format audit, end-to-end color test
  related: implement-hdr-and-tone-mapping, manage-color-profiles-in-images, author-pbr-materials, convert-video-color-spaces, fix-normal-map-problems
  version: '1.0'
  provenance: original
---

# Manage color in rendering

End state: every texture and constant has a declared encoding, all lighting and blending happen in one linear space, and a known input colour arrives on screen as expected.

## Discover

- Trace one colour by hand. sRGB 0.5 decodes to linear 0.214, and 18% grey encodes to about 118 of 255. If a value of 128 in a texture reads 0.5 in the shader, decoding is missing.
- Search shaders for `pow(x, 2.2)` and `pow(x, 1.0/2.2)`. Each is either redundant with an sRGB format or a sign that the format is wrong.

## Workflow

1. **Write the policy down.** For most projects: working space linear with Rec. 709 primaries, inputs tagged, one output encode. Choose a wider space such as ACEScg when assets or displays exceed 709, or saturated lighting looks wrong in 709.
2. **Tag by use:**

   | Data | Encoding |
   |---|---|
   | Base colour, emissive, UI art | sRGB format, decoded by the sampler |
   | Normal, roughness, metalness, height, masks, distance fields, LUTs | linear UNORM |
   | HDR environments, lightmaps | linear float or BC6H |
   | Vertex and light colours, hex constants | convert on the CPU at load |

3. **Let hardware convert.** sRGB formats decode before filtering and encode after blending. Doing it in the shader filters and blends encoded values, which darkens edges and minified textures.
4. **Encode manually for storage writes.** Compute shaders generally cannot write through an sRGB view, so create the image as UNORM with a mutable format and apply the piecewise sRGB function yourself.
5. **Generate mips in linear space**, and use premultiplied alpha so transparent texels do not bleed their hidden colour.
6. **Convert primaries with a matrix, on linear values.** Assigning a profile changes appearance; converting preserves it.
7. **Decide how UI blends.** Design tools usually blend in encoded space, so translucent panels differ from linear blending. Render UI to its own encoded target if it must match the design.

## Pitfalls

- An `_SRGB` swapchain view plus a shader-side gamma step encodes twice and gives a pale, low-contrast image. No step at all gives a dark one with harsh falloff.
- Storing linear colour in 8 bits produces bands in the shadows. Use sRGB, or 10 bits and more.
- ImGui and similar overlays write sRGB values and look bright on an sRGB target.
- Browser canvases and phones may be Display P3. Untagged output becomes oversaturated there.
- Decoding video needs its matrix, range and transfer. Assuming BT.601 for HD footage shifts greens and skin tones.

## Verify

- Draw a full-screen quad of `#808080` with lighting and tone mapping bypassed, and read the pixel: it must be 128, 128, 128. Repeat with `#FF8000`.
- Blend 50% white over black in linear. The result reads 188, not 128.
- Put a fine black and white checker beside a solid grey of linear 0.5. From a distance they match in brightness.
- Audit formats in a RenderDoc capture: list every bound texture whose name and encoding disagree with the policy.

## References

- [Khronos Data Format Specification: transfer functions](https://registry.khronos.org/DataFormat/specs/1.3/dataformat.1.3.html#TRANSFER_SRGB)
- [The importance of being linear (GPU Gems 3)](https://developer.nvidia.com/gpugems/gpugems3/part-iv-image-effects/chapter-24-importance-being-linear)
- [OpenColorIO documentation](https://opencolorio.readthedocs.io/en/latest/)
