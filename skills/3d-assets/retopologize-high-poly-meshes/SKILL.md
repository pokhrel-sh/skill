---
name: retopologize-high-poly-meshes
description: Rebuild a dense sculpt or scan as a clean low-poly mesh with edge flow suited to its use, choosing between automatic and manual methods. Use when a sculpt has millions of triangles, automatic quads spiral around limbs, deformation creases across the grain, or decimated meshes will not unwrap. Not for reducing a mesh that keeps its layout; see simplify-meshes-with-quality-control.
license: MIT
metadata:
  subcategory: capture
  technologies: blender, instant-meshes
  stage: implement
  level: mid
  environment: blender
  tools: blender
  outputs: low-poly quad mesh, distance check, bake-ready pair
  related: sculpt-and-finish-organic-models, bake-high-to-low-poly-maps, simplify-meshes-with-quality-control, model-game-ready-characters, uv-unwrap-for-texel-density
  version: '1.0'
  provenance: original
---

# Retopologise high-poly meshes

Edge flow is needed where something bends or subdivides. Everywhere else, matching the silhouette is enough, and automatic methods are fine.

## Decisions

| Asset | Method |
|---|---|
| Static prop, rock, scan | Decimate, unwrap automatically, bake. No quads required |
| Static prop that artists will edit | Automatic quad remesh with guides |
| Face, hands, anything skinned | Manual around joints and features, automatic patches between |
| Mechanical part | Remodel from measurements; faster and cleaner than tracing |

## Workflow

1. **Make a working copy** of the high poly at a few hundred thousand triangles. Snapping to millions is slow and catches on pores.
2. **Fix the target count from the closest view**, not from a percentage of the source.
3. **For the automatic path**, make the copy watertight and evenly dense, then:

   ```python
   import bpy

   bpy.ops.object.quadriflow_remesh(mode="FACES", target_faces=5000,
                                    use_preserve_sharp=True, use_preserve_boundary=True)
   ```

   The count is a target. A test asking for 2,000 faces returned 1,912. UV maps are discarded unless `preserve_attributes` is on.
4. **For the manual path**, set snapping to Face Project, turn on the retopology overlay, and add a Shrinkwrap modifier aimed at the high poly.
5. **Lay the key loops first**: eyes, mouth, nostril to jaw, neck, shoulder, elbow, knee, wrist and each knuckle. Then connect them.
6. **Put poles where nothing bends.** Five-edge poles belong on cheekbones, the shoulder blade or the side of the hip, never in the crease of a joint.
7. **Match loop counts between regions early.** For example, choose a finger's cross-section so the four fingers and thumb sum to what the wrist can absorb.
8. **Push vertices slightly out** on convex areas. A low poly that sits on the surface cuts inside every curve and loses volume. Finish with a light relax pass and a re-snap.
9. **Triangulate deliberately** on non-planar quads so the diagonal follows the form, before baking.

## Pitfalls

- **Spiral loops from automatic tools** look regular in a still image. Select one edge loop around the arm: if it does not close on itself, skinning will twist.
- **Shrinkwrap to nearest point jumps** between lips, fingers and layered cloth. Retopologise with the mouth open and fingers apart, or limit it to vertex groups.
- **Even density everywhere** spends half the budget on flat areas.
- **Symmetrising at the end** discards the asymmetry of the sculpt. Work symmetric, then snap each half to the real surface.
- **Leftover modifiers**: Shrinkwrap still live on export moves vertices if the target is missing.

## Verify

- Colour the low poly by distance to the high poly. Largest deviations sit in areas the normal map can cover, never on the outline.
- Compare black silhouettes at the closest gameplay distance from eight directions.
- Skin it roughly and bend each joint to 90 degrees before unwrapping.
- Render the wireframe from front, back, side, top and between the fingers; look for long thin triangles and loops that wander.

## References

- [Retopology in Blender](https://docs.blender.org/manual/en/latest/modeling/meshes/retopology.html)
- [Instant Meshes](https://github.com/wjakob/instant-meshes)
- [Shrinkwrap modifier options](https://docs.blender.org/manual/en/latest/modeling/modifiers/deform/shrinkwrap.html)
