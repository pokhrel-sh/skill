---
name: implement-stylized-and-toon-shading
description: Implement cel shading with controlled light ramps, clean outlines and art-directed face shadows that stay stable in motion. Use when toon bands shimmer or crawl, inverted-hull outlines break at hard edges or grow with distance, face shadows look dirty, or tone mapping washes out flat colours.
license: MIT
metadata:
  subcategory: shading
  technologies: hlsl, glsl, shader graph
  stage: implement
  level: mid
  environment: any
  tools: renderdoc, blender
  outputs: ramp lighting shader, outline pass, face shadow method
  related: implement-physically-based-shading, implement-hdr-and-tone-mapping, fix-shadow-artifacts, model-game-ready-characters
  version: '1.0'
  provenance: original
---

# Implement stylized and toon shading

End state: bands, outlines and colours match the concept art from every gameplay camera distance, without crawling edges.

## Discover

- Collect two or three approved reference frames and write down the band count, shadow tint, outline width in pixels and whether environments share the style. Tuning without a target never ends.
- Check whether characters have hard-edged normals or split UVs. This decides outline preparation.

## Workflow

1. **Build one light signal, then ramp it once.** Combine diffuse and shadow before quantising: `signal = min(halfLambert, shadow)`, then `color = ramp(signal)`. Ramping first and multiplying by a soft shadow afterwards adds a second grey band.
2. **Antialias band edges analytically**: `smoothstep(t - w, t + w, signal)` with `w = fwidth(signal)`. A ramp texture must be clamped, without mips and uncompressed, or edges blur at distance and block noise appears.
3. **Tint shadows, do not darken them.** Multiply by an authored shade colour per material. Scaling toward black produces the muddy look that flat styles avoid.
4. **Draw outlines** with one of these:

   | Method | Choose when |
   |---|---|
   | Inverted hull | Characters, artist-controlled width, silhouettes and some creases |
   | Depth, normal and ID edge detection | Whole scenes, uniform style, interior lines |

5. **Prepare hull normals.** Average positions' normals across split vertices offline, and store them in a spare channel (vertex colour or a UV set, in tangent space so skinning works). Extruding shading normals opens gaps on every hard edge.
6. **Extrude in clip space** for constant width: offset `clip.xy` by the projected normal, times `clip.w`, times `2 * widthPixels / resolution`. Clamp the width at long range so small figures do not become black blobs.
7. **Control the face separately.** Use a painted threshold map compared with the angle between light and head-forward, mirrored when the light crosses the centre line, and turn off received self-shadow there.
8. **Limit additional lights** to one ramped key light plus soft unquantised fills. Several ramped point lights create overlapping bands that pop as they move.

## Pitfalls

- A filmic tone curve desaturates and shifts flat colours. Exempt characters, use a near-linear curve, or author through the inverse.
- Hull outlines hide inside thin geometry such as hair cards or lips. Mask the width per vertex, and push the hull back slightly in depth.
- Outlines drawn after temporal antialiasing shimmer, and those drawn before need motion vectors that include the extrusion.
- Edge detection on raw depth gives false lines on floors at grazing angles. Scale the threshold by depth and by the view angle.
- Specular highlights as hard discs pop under normal-map noise. Use smoothed normals for the highlight.

## Verify

- Render a slow turntable and a slow light orbit to video. Bands and lines should slide smoothly, with no flicker frame to frame.
- Compare against the reference frames side by side, sampling the lit and shaded colours with an eyedropper.
- Check outline width in pixels at near, normal and far camera distances and at two resolutions.
- Rotate the light all the way around the face, checking for symmetric transitions and no jump at the front or back.

## References

- [Unity Toon Shader documentation](https://docs.unity3d.com/Packages/com.unity.toonshader@0.10/manual/index.html)
- [Guilty Gear Xrd's art style (GDC 2015)](https://www.gdcvault.com/play/1022031/GuiltyGearXrd-s-Art-Style-The)
