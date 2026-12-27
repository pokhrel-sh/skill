---
name: generate-lod-chains
description: Produce a series of detail levels with justified triangle counts, screen-size thresholds, shared materials and transitions that do not pop. Use when distant objects cost as much as near ones, level switches are visible, all levels were made with fixed 50% steps, or an engine does not recognise the levels in a file. Not for runtime selection code; see implement-lod-and-hlod-selection.
license: MIT
metadata:
  subcategory: optimization
  technologies: unity, unreal, gltf, blender
  stage: optimize
  level: senior
  environment: game engine
  tools: blender, gltfpack
  outputs: lod meshes, threshold table, transition capture
  related: implement-lod-and-hlod-selection, simplify-meshes-with-quality-control, create-impostors-and-billboards, optimize-enormous-asset-libraries, profile-gpu-frames
  version: '1.0'
  provenance: original
---

# Generate LOD chains

Each level exists for one range of screen sizes. Work backward from pixels on screen; distances follow from size and field of view.

## Workflow

1. **Convert distance to screen fraction** so thresholds work for any object and lens:

   ```text
   fraction = object_height / (2 * distance * tan(vertical_fov / 2))
   pixels   = fraction * screen_height
   ```

2. **Set the triangle count per level from pixel coverage.** GPUs shade in 2x2 blocks, so triangles smaller than a few pixels waste most of the work. Aim for average visible triangles of about 10 pixels or more in the middle of each range.
3. **Reduce by enough to matter.** Each level should have at most half the triangles of the previous one. A 20% reduction costs memory and a transition and saves nothing measurable.
4. **Choose the number of levels** from the object's range. A cup that is culled at 20 m needs one or two. A building seen across the map needs four and a far proxy.
5. **Generate every level from LOD0 or the high poly**, never from the previous level.
6. **Remove things by priority**: interior and underside, small bevels, bolts and cables, then silhouette detail. Drop material slots as well; a far level with three slots still costs three draw calls.
7. **Keep UVs and the texture set shared** across near levels, so switching does not load new textures. Use a small merged atlas from the first level where the object covers less than about 10% of screen height.
8. **Give shadows their own level**, usually one or two steps lower than the visible one, but not so low that the shadow visibly detaches.
9. **Name and export for the engine.** Unity builds an LOD Group from child meshes named `NAME_LOD0`, `NAME_LOD1` and so on. Core glTF has no LOD concept; the `MSFT_lod` extension exists and many loaders ignore it.

## Pitfalls

- **Switching at one threshold in both directions** flickers when the camera hovers there. Add 5-10% hysteresis.
- **Zoom and field-of-view changes** break distance-based thresholds. A sniper scope shows LOD3 at full screen.
- **Volume loss** makes thin objects such as branches fade away with distance. Scale up the remaining cards to preserve total coverage.
- **Averaged normals** in low levels change brightness, which is noticed more than shape. Transfer normals from LOD0.
- **LOD0 that is never seen** still ships in memory. Log which levels are actually displayed during a playthrough.
- **Skinned characters** should also drop bones and influences by level, since skinning cost can exceed rasterisation in crowds.

## Verify

- Lock each level at its switching distance and compare it with the previous level in still images from several directions around the object, including against a bright sky.
- Record a slow approach at the real field of view, then step frame by frame through the switches.
- Capture GPU time and total triangles in the densest scene with levels on and off. Keep a level only if it earns its memory.
- Show an overlay coloured by level and look for the wrong level near the camera.

## References

- [Level of detail in Unity](https://docs.unity3d.com/Manual/LevelOfDetail.html)
- [Creating and using LODs in Unreal Engine](https://dev.epicgames.com/documentation/en-us/unreal-engine/creating-and-using-lods-in-unreal-engine)
- [gltfpack simplification options](https://meshoptimizer.org/gltf/)
