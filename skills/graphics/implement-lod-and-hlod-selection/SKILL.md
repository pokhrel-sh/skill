---
name: implement-lod-and-hlod-selection
description: Select level of detail by projected error, avoid popping with hysteresis and crossfades, and merge distant clusters into HLOD proxies. Use when objects pop while approaching, LODs flicker at a boundary, zooming a scope shows low-poly models, or thousands of distant props dominate draw calls. To author the LOD meshes themselves see generate-lod-chains.
license: MIT
metadata:
  subcategory: geometry
  technologies: c++, hlsl, unity, unreal, meshoptimizer
  stage: implement
  level: mid
  environment: any
  tools: renderdoc, engine lod views
  outputs: lod metric, transition method, hlod build and streaming rules
  related: generate-lod-chains, simplify-meshes-with-quality-control, create-impostors-and-billboards, implement-gpu-driven-rendering, optimize-enormous-asset-libraries
  version: '1.0'
  provenance: original
---

# Implement LOD and HLOD selection

End state: a level changes only when its geometric error would be about a pixel, transitions are not noticed at gameplay speed, and far regions draw as a few merged proxies.

## Workflow

1. **Select by projected error, not distance:**

   ```text
   pixels = error_m * screenHeight / (2 * distance * tan(verticalFov / 2))
   ```

   Use the simplifier's reported error in metres, multiplied by the instance's scale. Choose the coarsest level with `pixels` below the threshold, starting at 1. Field of view and resolution are then handled automatically, including scopes.
2. **Measure distance to the bounding sphere's surface**, clamped to a small positive value. Distance to the centre makes large buildings too coarse when the player stands at a wall.
3. **Add hysteresis**: require the error to pass the threshold by 10 to 20% before switching back.
4. **Hide the switch** using one of:
   - Dithered crossfade for a fraction of a second, drawing both levels meanwhile. Simple, and it works with temporal filtering.
   - Geomorphing, for terrain and controlled topologies.
   - An instantaneous swap at sub-pixel error, which needs no transition.
5. **Relate it to triangle density.** Triangles below a pixel or two waste quad shading, so a coarser level can look better as well as run faster.
6. **Build HLODs** by grouping static objects spatially, merging, simplifying, and baking materials into an atlas. Replace a group only when **all** its members have reached their last level.
7. **Stream with the metric.** Unload source meshes once the proxy shows, keeping a margin so that turning round does not thrash the disk.
8. **Bias shadow and reflection views** one level coarser, but never let the caster differ from the receiver so much that it shadows itself.

## Pitfalls

- With an upscaler, use the render height for triangle cost and the output height for visible error. Many engines use one for both.
- Split-screen views need independent levels. Storing the current one on the object makes two cameras fight.
- Simplified normals and UV seams pop more than silhouettes. Include attributes in the error, for example with `meshopt_simplifyWithAttributes`.
- For cluster hierarchies, error must be monotonic from child to parent and shared by a whole group, or cracks open between neighbouring clusters.
- An HLOD atlas lit differently from its sources changes tone at the switch. Bake base colour, not lit colour.
- Skinned LODs that drop bones shift attached weapons. Keep the socket bones.

## Verify

- Render each switch as two stills, one per level at the switching distance, and diff them. Reject visible silhouette changes.
- Tint by level and record a walk and a fast flight. Bands should be even, with no flicker at boundaries.
- Compare the forced-highest-level image with the automatic one along a scripted path.
- Zoom the camera from 90 to 10 degrees while stationary: levels must rise.
- Chart triangles, draws and streamed memory against camera position before and after HLODs.

## References

- [meshoptimizer simplification](https://github.com/zeux/meshoptimizer#simplification)
- [Unreal World Partition HLOD](https://dev.epicgames.com/documentation/en-us/unreal-engine/world-partition---hierarchical-level-of-detail-in-unreal-engine)
- [Unity LOD Group](https://docs.unity3d.com/Manual/class-LODGroup.html)
