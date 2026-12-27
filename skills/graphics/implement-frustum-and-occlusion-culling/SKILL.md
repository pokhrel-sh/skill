---
name: implement-frustum-and-occlusion-culling
description: Implement frustum, distance and occlusion culling that is conservative, fast and debuggable, with separate visibility for shadows. Use when objects pop at screen edges, vanish near doorways, large meshes disappear while visible, shadows disappear when their caster leaves the view, or the CPU spends milliseconds testing bounds. For indirect GPU submission see implement-gpu-driven-rendering.
license: MIT
metadata:
  subcategory: geometry
  technologies: c++, hlsl, glsl
  stage: implement
  level: mid
  environment: any
  tools: renderdoc, cpu profiler
  outputs: culling module, depth pyramid pass, freeze-camera debug mode
  related: implement-gpu-driven-rendering, implement-lod-and-hlod-selection, implement-cascaded-shadow-maps, write-portable-simd-code, implement-collision-detection-broadphase
  version: '1.0'
  provenance: original
---

# Implement frustum and occlusion culling

End state: nothing visible is ever rejected, most invisible work is, and culling costs clearly less than it saves.

## Workflow

1. **Extract planes from the view-projection matrix** by adding and subtracting rows, then normalise them. With depth 0 to 1, one of the depth planes is row 3 alone rather than `row4 + row3`. With an infinite projection the far plane has a zero normal, so skip it instead of normalising by zero.
2. **Test boxes with the centre and extents form**: reject when `dot(n, c) + d < -dot(abs(n), e)`. Transform extents by the absolute value of the 3x3 matrix, which avoids eight corner transforms.
3. **Keep bounds in structure-of-arrays** layout and test 4 or 8 at a time. For up to tens of thousands of objects, a linear SIMD pass often beats a tree. Add a hierarchy when the profile says so.
4. **Choose an occlusion method:**

   | Method | Choose when |
   |---|---|
   | Portals or precomputed visibility | Static interiors |
   | CPU software rasteriser with hand-made occluders | Results are needed before submission, few large occluders |
   | Depth pyramid test on the GPU | Many objects and indirect drawing |
   | Hardware occlusion queries | Few expensive objects; read results a frame or more late |

5. **Build the depth pyramid conservatively**: keep the **farthest** depth of each group, which is `min` under reversed Z and `max` otherwise. For odd dimensions include the extra row or column.
6. **Pick the mip** at which the object's screen rectangle covers at most 2x2 texels, and compare its **nearest** depth with the farthest of those texels.
7. **Compute separate visibility for each view**: main camera, every shadow cascade, reflections. A caster outside the camera view may still throw a visible shadow.

## Pitfalls

- Boxes crossing the near plane project to nonsense. Treat them as visible, which is the usual fix for objects vanishing at close range.
- Bounds computed from the bind pose miss animated limbs, and vertex shader wind moves geometry beyond its box. Pad them or compute per-animation bounds.
- Boxes much larger than the frustum pass every plane test although they lie outside a corner. This false positive is harmless; do not "fix" it by making the test tighter and unsafe.
- Testing this frame's objects against last frame's depth without reprojection makes them flash when the camera turns. Add a second pass for the newly revealed.
- Transparent and alpha-tested objects must not act as occluders in a CPU rasteriser.

## Verify

- Freeze the culling camera and fly outside to see the retained set. Draw rejected bounds in red.
- Render a scripted path with culling on and off, and diff every image. Any difference is a visibility error.
- Unit-test boxes that touch planes, contain the camera, straddle the near plane and have zero size.
- Report objects tested, rejected by each stage, and time saved. Remove a stage that rejects under a few percent.

## References

- [Fast extraction of viewing frustum planes (Gribb and Hartmann)](https://www.gamedevs.org/uploads/fast-extraction-viewing-frustum-planes-from-world-view-projection-matrix.pdf)
- [Masked software occlusion culling](https://github.com/GameTechDev/MaskedOcclusionCulling)
- [Occlusion queries in D3D12](https://learn.microsoft.com/en-us/windows/win32/direct3d12/predication-queries)
