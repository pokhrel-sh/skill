---
name: fix-shadow-artifacts
description: Diagnose shadow map defects from their appearance and apply the matching fix for acne, peter-panning, light leaks, shimmering, terminator bands and missing shadows. Use when surfaces show striped or moire self-shadowing, shadows detach from feet, light leaks under walls, or changing depth bias fixes one scene and breaks another.
license: MIT
metadata:
  subcategory: lighting
  technologies: hlsl, glsl, direct3d 12, vulkan, unity, unreal
  stage: debug
  level: mid
  environment: any
  tools: renderdoc
  outputs: identified artifact, bias settings, regression scene
  related: implement-cascaded-shadow-maps, debug-frames-with-renderdoc, implement-hardware-ray-tracing, optimize-for-tile-based-mobile-gpus
  version: '1.0'
  provenance: original
---

# Fix shadow artifacts

End state: the artefact is identified by experiment, the smallest correct fix is in place, and a test scene keeps it fixed.

## Discover

Freeze the camera and light, then change one factor at a time:

| Experiment | If the artefact changes |
|---|---|
| Double the map resolution | Stripes get finer: it is a sampling bias problem (acne) |
| Point sampling, no filter | Leak or halo disappears: the kernel reaches past the bias |
| Bias set to zero | Detached shadows reconnect: peter-panning |
| Shadow lookups forced to lit | Dark band remains on curves: a shading-normal terminator, not the shadow map |
| Stationary camera, still flickers | Depth write or synchronisation fault, not aliasing |

## Workflow

1. **Get the sign right.** Under reversed Z the bias must be **negative** in the depth-state units, and the comparison is greater-equal. A sign error behaves like "bias makes it worse".
2. **Apply a normal offset first.** Shift the lookup position along the geometric normal by about 1 to 2 texels in world units, multiplied by `sin(angle)` between normal and light. It removes acne on slopes without moving the contact point much.
3. **Add slope-scaled bias** at 1 to 2 for the remainder, then a small constant. Clamp the slope part, since it goes to infinity at grazing angles.
4. **Mind the constant's units.** On `D16` or `D24` one unit is the format's smallest step. On `D32_FLOAT` it is relative to the exponent of the largest depth in the primitive, so a value ported between formats has a different effect at every distance.
5. **Scale bias with the filter.** A 7x7 kernel samples three texels away, so receivers need roughly that many texels of offset, or a receiver-plane bias.
6. **Fix leaks in the geometry.** Single-sided or paper-thin walls leak at any setting. Give them thickness, add shadow-only blockers and overlap wall and floor pieces.
7. **Fix the terminator** on low-poly curves by offsetting the receiver toward the smooth surface, or by fading shadows as the geometric `NoL` approaches zero.

## Pitfalls

- Rendering back faces into the map hides acne on lit faces, but moves it to the unlit side, breaks open meshes and causes leaks where walls meet floors.
- Using the normal-mapped normal for the offset makes shadows wobble with the texture. Use the vertex normal.
- Spot and point light depth is non-linear, so one constant bias is too strong near the light and too weak far away. Bias in linear or world distance.
- Alpha-tested foliage without `discard` in the shadow pass casts solid rectangles. With mips, coverage shrinks and shadows thin out in the distance.
- Main view and shadow view using different LODs produce self-shadowing that no bias cures.
- Undefined or out-of-range lookups should return lit: set a border colour or test the bounds.

## Verify

- Keep a scene with a sphere, a 45 degree ramp, a thin wall, stairs, a character's feet and a grazing sun, and store images at noon and low sun.
- Inspect contact points at gameplay distance. Gaps under feet of more than one or two screen pixels mean too much bias.
- Compare with a ray-traced shadow mask of the same view where the hardware allows it.
- In a RenderDoc pixel history, debug one failing pixel and compare the stored and reference depth numerically.

## References

- [Common techniques to improve shadow depth maps](https://learn.microsoft.com/en-us/windows/win32/dxtecharts/common-techniques-to-improve-shadow-depth-maps)
- [Direct3D depth bias formula](https://learn.microsoft.com/en-us/windows/win32/direct3d11/d3d10-graphics-programming-guide-output-merger-stage-depth-bias)
