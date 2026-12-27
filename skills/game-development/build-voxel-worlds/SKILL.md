---
name: build-voxel-worlds
description: Build editable block or smooth voxel worlds with compact chunk storage, fast meshing, flood-fill light and background streaming. Use when a Minecraft-like world runs out of memory, breaking a block hitches, chunk borders show gaps or dark faces, light leaks after edits, or greedy meshing breaks textures and ambient occlusion. Not for heightmap landscapes; see generate-procedural-terrain.
license: MIT
metadata:
  subcategory: worlds
  technologies: any, cpp, rust, csharp
  stage: implement
  level: senior
  environment: any
  tools: profiler, renderdoc
  outputs: chunk storage, mesher, light propagation, streaming queue
  related: generate-procedural-terrain, optimize-cpp-cache-locality, render-massive-instanced-scenes, eliminate-game-frame-hitches, implement-frustum-and-occlusion-culling
  version: '1.0'
  provenance: original
---

# Build voxel worlds

End state: an edit appears within a frame or two, memory at full view distance is known in advance, and moving fast never exposes holes or stalls the main thread.

## Discover

Work out memory before writing code. A 32³ chunk has 32,768 cells, or 64 KB at two bytes each. A radius of 16 chunks and a height of 8 is 33 × 33 × 8 = 8,712 chunks, about 545 MB before meshes. That number decides the storage format.

## Workflow

1. **Palette-compress chunks.** Keep a list of the distinct block types in the chunk and bit-packed indices. With 16 types or fewer an index takes 4 bits, so 16 KB; a uniform chunk (all air or all stone) stores one value. Widen the index when the palette overflows.
2. **Store sparse extras apart.** Chests, signs and rotation data go in a side table keyed by cell.
3. **Mesh only exposed faces**, with a copy of the chunk padded by one cell from its six neighbours (26 for corner ambient occlusion). Snapshot, then mesh on a worker, and never read live neighbours from the thread.
4. **Start with culled faces; adopt greedy meshing when vertex count is the measured limit.** Merge only faces equal in block type, light *and* all four occlusion values, or shading smears across the quad.
5. **Pack vertices**: 5 to 6 bits per axis, 3 for the normal, then texture layer, light and occlusion fit in 8 bytes. Use a texture array, because an atlas cannot repeat over a merged quad without bleeding.
6. **Propagate light with a queue** (breadth first). Removal takes two passes: clear cells whose light came from the removed source and collect brighter neighbours, then refill from these.
7. **Prioritise work**: player edits first and in the same frame if possible, then chunks in view by distance, then the rest. Upload under a per-frame byte budget.
8. **Save only modified chunks.** The rest comes back from the seed.

## Decisions

| World | Surface |
|---|---|
| Blocks | Culled or greedy quads |
| Smooth, diggable ground | Marching cubes with Transvoxel transition cells between detail levels |
| Sharp edges and smooth surfaces together | Dual contouring; harder to keep manifold |
| Tiny voxels, destruction | Ray-traced sparse structures; meshing no longer pays |

## Pitfalls

- **Editing a border cell and remeshing one chunk.** The neighbour's hidden face stays hidden and you see through the world. Dirty up to three adjacent chunks, plus diagonals with ambient occlusion.
- **Ambient occlusion with a fixed quad diagonal** interpolates differently by orientation and shows creases. Flip the diagonal when `a00 + a11 > a01 + a10`.
- **Greedy quads create T-junctions**, seen as sparkling pinholes at a distance. Choose a clear colour close to the terrain, or extend quads slightly.
- **A stale mesh job finishes after a newer edit** and overwrites it. Tag jobs with the chunk's version and drop old results.
- **Negative coordinates.** `-1 / 32` is 0 in C and `-1 % 32` is -1. Use arithmetic shift and mask with power-of-two sizes.
- **Physics colliders built from the render mesh** cost more than meshing. Test the character against cells directly.
- **Unloading right at the view limit** makes chunks thrash as the player steps back and forth. Unload two chunks further out than you load.

## Verify

- Break and place blocks in chunk corners in all eight octants around the origin, and inspect each from several angles for holes and dark faces.
- Place and remove 1,000 random lamps; the light grid equals a full recalculation.
- Fly at maximum speed for five minutes. Log frame-time peaks, chunk backlog and memory, which must level off.
- Save, reload and compare chunk hashes.

## References

- [Meshing in a Minecraft game](https://0fps.net/2012/06/30/meshing-in-a-minecraft-game/)
- [Ambient occlusion for Minecraft-like worlds](https://0fps.net/2013/07/03/ambient-occlusion-for-minecraft-like-worlds/)
- [The Transvoxel algorithm](https://transvoxel.org/)
