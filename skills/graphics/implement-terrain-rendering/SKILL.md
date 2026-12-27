---
name: implement-terrain-rendering
description: Render large terrain from heightmaps with continuous LOD, crack-free borders, layered materials and precise coordinates. Use when gaps or T-junction cracks appear between tiles, slopes show terraces, textures repeat into the distance, terrain swims while moving, or physics disagrees with the visible ground. To create the heights see generate-procedural-terrain.
license: MIT
metadata:
  subcategory: geometry
  technologies: hlsl, glsl, compute shaders
  stage: implement
  level: senior
  environment: any
  tools: renderdoc, gpu profiler
  outputs: terrain lod system, tile format, layered material shader
  related: generate-procedural-terrain, model-terrain-and-landscapes, implement-lod-and-hlod-selection, process-elevation-models, build-3d-tiles-city-scenes
  version: '1.0'
  provenance: original
---

# Implement terrain rendering

End state: terrain to the horizon with a nearly constant triangle count, no cracks or popping, and a visible surface that matches collision.

## Decisions

| Approach | Choose when |
|---|---|
| Quadtree with vertex morphing (CDLOD) | Default for heightfields; works with streaming tiles |
| Geometry clipmaps | Very uniform terrain and a flat, simple update scheme |
| Tessellation or mesh shaders | Fine displacement close to the camera is needed |
| Ordinary meshes with cluster LOD | Overhangs, caves, or an engine with virtual geometry |

## Workflow

1. **Compute height precision before anything else.** Steps are `range / 65535` for 16-bit data. A 4 km range gives 6 cm steps, which is fine for shape but shows as terraces when normals are derived from it. Filter normals over a wider footprint, store them separately, or give each tile its own offset and scale.
2. **Fix the sampling convention**: a tile of 256 cells needs 257 vertices, with the border row duplicated in both tiles. Vertices sit on texel centres, so `uv = (i + 0.5) / 257`. Being off by half a texel is the usual cause of seams.
3. **Draw one shared grid mesh** per quadtree node, displaced in the vertex shader by reading the height with an explicit mip.
4. **Morph near the end of each level's range.** Move odd vertices onto the edges of the coarser grid as distance approaches the switch. Neighbours then match exactly, without skirts or stitching strips.
5. **Constrain neighbours** to differ by at most one level, and derive the morph factor from the **vertex** position, not the node.
6. **Blend materials by height**, so rocks poke through sand, rather than linear mixing. Sample only the strongest three or four layers.
7. **Break repetition** by mixing two scales and distance-based detail fading. Use triplanar projection only where the slope exceeds about 45 degrees, as it triples samples.
8. **Render relative to the camera** and rebase tile origins in double precision on the CPU.

## Pitfalls

- Quads must split along the same diagonal in rendering and physics, or feet sink and wheels jitter on slopes.
- Collision built from a lower level than the one displayed near the player causes floating objects. Use the finest data within interaction range.
- Culling needs each node's minimum and maximum height. Flat boxes make peaks vanish at the top of the screen.
- Holes and tunnels made by discarding pixels disable early depth rejection for the whole draw. Split those patches into a separate draw.
- Block-compressed heightmaps terrace badly. Use `R16_UNORM` with lossless storage on disk.
- Morphing also has to run in shadow passes with the **main** camera's position.

## Verify

- Show a wireframe coloured by level while flying low and fast. No cracks against a bright magenta clear colour.
- Put a grazing sun over a gentle slope to reveal steps and tile borders in the normals.
- Drop a few hundred physics spheres and check that they rest on the visible surface to within a centimetre or so.
- Compare the image at a tile corner from all four neighbouring tiles, and at 100 km from the origin.

## References

- [Continuous distance-dependent level of detail (CDLOD)](https://github.com/fstrugar/CDLOD)
- [Terrain rendering using GPU-based geometry clipmaps](https://developer.nvidia.com/gpugems/gpugems2/part-i-geometric-complexity/chapter-2-terrain-rendering-using-gpu-based-geometry)
