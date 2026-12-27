---
name: generate-procedural-terrain
description: Generate believable, playable terrain from noise, domain warping, erosion and biome masks, without seams or precision artefacts. Use when noise terrain looks like uniform lumps, chunk borders show cracks or lighting lines, mountains lack valleys, terrain steps or shakes far from the origin, or rivers run uphill. Not for drawing it efficiently; see implement-terrain-rendering.
license: MIT
metadata:
  subcategory: worlds
  technologies: any, unity, unreal engine
  stage: implement
  level: senior
  environment: any
  tools: heightmap viewer, profiler
  outputs: terrain generator, biome masks, seam and slope tests
  related: implement-terrain-rendering, model-terrain-and-landscapes, build-voxel-worlds, generate-procedural-dungeons-and-levels, write-compute-shader-algorithms
  version: '1.0'
  provenance: original
---

# Generate procedural terrain

End state: from the player's eye height the land reads as mountains, valleys and plains with intent, chunks join invisibly, routes between points of interest are walkable, and the same coordinates always give the same ground.

## Workflow

1. **Set scale in metres first.** Decide the width of a mountain and the height of a cliff relative to walking speed. Frequency is 1 / feature size; most lumpy terrain is just one scale everywhere.
2. **Separate the roles.** One very low-frequency field decides *where* mountains are, others decide *what they look like*:

   ```text
   continent = fbm(p / 8000)
   mountain  = ridged(warp(p) / 1500) * smoothstep(0.4, 0.7, continent)
   detail    = fbm(p / 60) * slope_or_mountain_mask
   height    = base_curve(continent) + 900 * mountain + 4 * detail
   ```

   Remapping through a hand-drawn curve (`base_curve`) creates plains, shelves and coasts, which summed noise never does.
3. **Warp the domain** by offsetting the input coordinates with another noise field before sampling. It breaks up the round blobs for the cost of two more samples.
4. **Reduce detail on steep slopes.** Accumulate noise derivatives across octaves and damp later octaves where the slope is already high; peaks stay sharp and valleys smooth.
5. **Erode, if the area is bounded.** Droplet hydraulic erosion plus thermal slumping produces drainage patterns that noise cannot. It depends on neighbours, so it does not suit endless chunks unless you generate with a wide overlap or erode a coarse global map offline.
6. **Derive biomes from fields** (temperature, moisture, height, slope), blending the *weights* rather than switching heights at borders.
7. **Place gameplay last, then carve for it**: flatten building sites, cut roads with a maximum grade, and check that they connect.

## Engine constraints

- Unity heightmaps are 2^n + 1 samples per side, and `SetHeights` takes an array indexed `[y, x]`. Swapping them mirrors the terrain, so features no longer match the masks.
- Unreal stores 16 bits over -256 to 256 m at the default Z scale of 100. Import sizes should come from its recommended list, for example 1009, 2017 or 4033, or edges are padded.

## Pitfalls

- **Gradient noise sampled at whole numbers is always zero.** `noise(x, z)` with integer coordinates gives a perfectly flat map. Divide by the feature size and add an offset.
- **Normalising each chunk by its own minimum and maximum** guarantees seams. Use the theoretical or global range.
- **Normals calculated inside a chunk only** make a lighting line at the border even when heights match. Sample one extra row on every side.
- **32-bit float coordinates** resolve only 7.8 mm at 100 km, and high-frequency octaves turn into steps earlier. Subtract an integer cell origin per octave, or use double for the input.
- **Aligned octaves.** All of them cross zero at the origin, giving a visible star there. Rotate and offset each octave.
- **8-bit heightmap export** produces terraces. Use 16-bit PNG, RAW or EXR.
- **Rivers drawn from noise** ignore gravity. Trace them downhill on filled terrain, then carve.

## Verify

- Fly and *walk* it. Capture ten random viewpoints at eye height with midday and low sun; low light exposes ridges, seams and repeated bumps.
- Compare shared-edge heights and normals of adjacent chunks generated in different order on different threads. They are bit-identical.
- Histogram the slopes: the walkable proportion matches the design, and no spike occurs at the clamp.
- Generate at 0, 10 km and 100 km from the origin and look at the same detail level for stepping.
- Path-find between all points of interest; none may be isolated.

## References

- [Making maps with noise functions](https://www.redblobgames.com/maps/terrain-from-noise/)
- [Noise derivatives and fbm](https://iquilezles.org/articles/morenoise/)
- [Unity TerrainData.SetHeights](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/terraindata/setheights)
- [Unreal Landscape technical guide](https://dev.epicgames.com/documentation/en-us/unreal-engine/landscape-technical-guide-in-unreal-engine)
