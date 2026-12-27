---
name: render-text-with-sdf-fonts
description: Render crisp scalable text with signed or multi-channel distance field atlases, correct antialiasing width, layout and effects. Use when text is blurry or jagged when scaled or rotated, corners look rounded, glyphs are upside down or overlap, small labels are unreadable, or outlines clip at the glyph box.
license: MIT
metadata:
  subcategory: geometry
  technologies: msdfgen, glsl, hlsl, wgsl, harfbuzz
  stage: implement
  level: mid
  environment: any
  tools: msdf-atlas-gen
  outputs: font atlas and metrics, text shader, layout code
  related: build-game-hud-and-menus, manage-color-in-rendering, localize-games, build-gpu-accelerated-desktop-ui
  version: '1.0'
  provenance: original
---

# Render text with SDF fonts

End state: one atlas gives sharp text from small labels to full-screen titles, in 2D and 3D, with predictable edge softness.

## Decisions

- **Text mostly at one or two fixed sizes under about 14 px**: use a hinted rasteriser such as FreeType at the exact size. Distance fields drop hinting and thin strokes turn grey.
- **Scaled, rotated or world-space text**: MSDF, which keeps corners sharp.
- **Glows, soft shadows or wide rounded outlines**: MTSDF, which adds a true distance in alpha. The multi-channel median is not a real distance away from the edge.
- **Large scripts such as Chinese**: fill the atlas on demand, or draw outlines directly on the GPU.

## Workflow

1. **Generate the atlas:**

   ```bash
   msdf-atlas-gen -font Font.ttf -charset charset.txt -type mtsdf \
     -size 40 -pxrange 4 -yorigin top -format png -imageout atlas.png -json atlas.json
   ```

   `-pxrange` defaults to 2. Raise it when effects extend beyond the outline, because the field cannot describe anything past half that range. The y origin defaults to **bottom**, the source of upside-down glyphs.
2. **Upload as linear UNORM**, never sRGB, with bilinear filtering. Avoid block compression, which breaks the correlation between channels and causes specks.
3. **Shade with a screen-derived width:**

   ```glsl
   float median(vec3 v) { return max(min(v.r, v.g), min(max(v.r, v.g), v.b)); }

   float screenPxRange() {
       vec2 unitRange = vec2(pxRange) / vec2(textureSize(atlas, 0));
       vec2 screenTexSize = vec2(1.0) / fwidth(uv);
       return max(0.5 * dot(unitRange, screenTexSize), 1.0);
   }

   float opacity = clamp(screenPxRange() * (median(texture(atlas, uv).rgb) - 0.5) + 0.5, 0.0, 1.0);
   ```

4. **Shape with HarfBuzz** if you support ligatures, Arabic, Indic scripts or emoji. Summing advances is sufficient only for simple Latin text with kerning.
5. **Place quads from the plane bounds** in the JSON, which are in em units, and the atlas bounds in pixels. Do not use the advance as the quad width.
6. **Blend premultiplied**, drawing outline and fill in one quad so that neighbouring outlines do not cover earlier letters.

## Pitfalls

- When `screenPxRange()` is below 2, antialiasing starts to fail. Text minified past that needs a larger pixel range, a second atlas or bitmap glyphs.
- Conventional mipmaps average channels and break the median. Leave them off, or use the true distance in alpha for minified text.
- A fixed smoothing constant looks right at one size only. Derive it from derivatives.
- Fonts with overlapping contours show holes or lines inside strokes. Keep the tool's default preprocessing on, or add `-overlap` and `-scanline`.
- Light text on dark looks heavier than the reverse when blending in linear space. Adjust the threshold by contrast if designers compare with an operating system's text.

## Verify

- Render the same string at 10, 14, 24, 72 and 400 px, plus at 30 degrees of rotation, and compare crops with FreeType output.
- Inspect sharp corners (`A`, `M`, `4`) and thin joins at 400 px for specks and rounding.
- Draw a grid of quad outlines to check clipping of the largest effect.
- Test a string with combining marks, a right-to-left word and a missing glyph.

## References

- [msdfgen: using a multi-channel distance field](https://github.com/Chlumsky/msdfgen#using-a-multi-channel-distance-field)
- [msdf-atlas-gen options](https://github.com/Chlumsky/msdf-atlas-gen)
- [HarfBuzz manual](https://harfbuzz.github.io/)
