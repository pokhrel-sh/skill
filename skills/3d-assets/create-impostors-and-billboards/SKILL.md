---
name: create-impostors-and-billboards
description: Replace distant trees, buildings and crowds with captured images that still respond to view direction and light, and blend with the real mesh. Use when forests are too expensive, billboards spin or look flat, impostors show dark halos, or the swap is obvious. Not for mesh levels at closer range; see generate-lod-chains.
license: MIT
metadata:
  subcategory: optimization
  technologies: unity, unreal, godot, blender
  stage: optimize
  level: senior
  environment: game engine
  tools: blender, game engine
  outputs: impostor atlas set, card mesh, transition settings
  related: generate-lod-chains, render-massive-instanced-scenes, implement-lod-and-hlod-selection, reduce-draw-calls-and-overdraw, build-trim-sheets-and-atlases
  version: '1.0'
  provenance: original
---

# Create impostors and billboards

An impostor stores how an object looks from many directions. It succeeds when the swap happens below the size at which a viewer can tell.

## Decisions

| Object and view | Technique |
|---|---|
| Ground-level camera, small plants | Two or three crossed cards |
| Trees seen from the ground, always upright | Billboard rotating about the vertical axis, 8 captured directions |
| Seen from any angle, aircraft or strategy camera | Octahedral impostor, full sphere or upper half |
| Building or cliff at long range | Low-poly proxy with a baked texture, since boxes show parallax errors badly |

## Workflow

1. **Choose the switch size.** Impostors usually hold up when the object is below roughly the pixel size of one captured frame. A 2048 atlas with 12 x 12 frames has about 170 pixels per frame, so switch under 170 pixels tall.
2. **Capture orthographically** around the bounding sphere's centre, with the same sphere for every frame.
3. **Store several channels**: base colour with alpha, world- or object-space normal, depth from the capture plane, and occlusion or roughness. Capture unlit, so scene lighting applies later.
4. **Dilate colour and normal** well past the silhouette before generating mips. Transparent black pixels next to leaves are what cause dark halos.
5. **Generate mips with coverage preserved**: scale each level's alpha so the share of pixels above the cutoff stays constant. Otherwise forests thin out with distance.
6. **Blend the three nearest frames** in the shader for octahedral layouts, shifting each lookup by stored depth to reduce ghosting.
7. **Fit the card to the silhouette** with a 6-8 sided polygon. Trees on square quads spend more than half their pixels on discarded fragments.
8. **Cross-fade with a dither** over a short distance band, timed by distance and not by seconds, so a stationary camera never sees a half-finished transition.
9. **Decide on shadows.** Cards facing the camera cast wrong shadows. Use the low-poly mesh for shadow casting, or face the card to the light in the shadow pass.

## Pitfalls

- **World-space normals captured once are wrong for rotated instances.** Store in object space and rotate by the instance transform, or every tree is lit from the same side.
- **Alpha blending in forests** sorts wrongly and multiplies overdraw. Use alpha test, with alpha-to-coverage where multisampling is available.
- **Different material response**: subsurface or two-sided foliage goes darker as an impostor. Match average brightness at the switch by adjusting the capture, not the light.
- **Memory grows with variety.** Five channels at 2K for 40 species exceeds many scene budgets; share atlases or lower the frame count.
- **Wind stops at the switch.** Add slight card sway or start the transition beyond where motion is visible.

## Verify

- Place mesh and impostor side by side at the switching distance and rotate the light through a full day. Average brightness and shadow side match.
- Circle the object at constant distance, then fly over it. Look for snapping between frames and doubled trunks.
- Compare GPU time and overdraw for the forest view before and after, at native resolution.
- Look toward the sun, where halos and thin coverage are most visible.

## References

- [Octahedral impostors, original write-up](https://shaderbits.com/blog/octahedral-impostors)
- [Open-source octahedral impostors for Godot](https://github.com/wojtekpil/Godot-Octahedral-Impostors)
- [Level of detail in Unity](https://docs.unity3d.com/Manual/LevelOfDetail.html)
