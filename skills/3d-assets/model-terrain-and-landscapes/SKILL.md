---
name: model-terrain-and-landscapes
description: Create believable terrain assets from elevation data or authored heightmaps, with correct vertical scale, bit depth, cliffs and material masks. Use when imported heightmaps show stair-step terraces, mountains look like bumpy blankets, elevation is exaggerated, or an engine rejects the heightmap size. Not for noise algorithms; see generate-procedural-terrain. Not for runtime rendering; see implement-terrain-rendering.
license: MIT
metadata:
  subcategory: modeling
  technologies: blender, unreal, unity, gdal
  stage: implement
  level: mid
  environment: blender or game engine
  tools: blender, gdal
  outputs: 16-bit heightmap, material masks, terrain mesh, scale notes
  related: generate-procedural-terrain, implement-terrain-rendering, process-elevation-models, implement-lod-and-hlod-selection, author-pbr-materials
  version: '1.0'
  provenance: original
---

# Model terrain and landscapes

Terrain is a measurement before it is art. Settle metres per pixel and metres per grey level first, since every later judgement of steepness depends on both.

## Workflow

1. **Write the numbers down**: ground width in metres, pixels across, lowest and highest elevation. Horizontal spacing is width divided by (pixels - 1).
2. **Prepare real elevation in a projected metric system.** Data in latitude and longitude has degree-sized pixels that are narrower east to west away from the equator, so hills stretch. Reproject before exporting.
3. **Keep at least 16 bits throughout.** Eight bits spread over 500 m of relief give steps of about 2 m, which no smoothing removes convincingly. Use 16-bit PNG, R16 or 32-bit float.
4. **Match the engine's grid.** Unreal sizes follow components: 505, 1009, 2017, 4033 or 8129 vertices per side. A 2048 or 4096 image is resampled or padded.
5. **Set the vertical scale by formula.** Unreal stores heights as -256 to 255.992 multiplied by the Z scale, so for a total height range in centimetres the Z scale is range x 0.001953125. A 1,000 m range needs 195.3.
6. **In Blender, set the heightmap image to Non-Color** before connecting it to displacement. A 16-bit PNG loads as sRGB by default, which bends every slope and flattens lowlands.
7. **Shape by process**: large landform, drainage network, then erosion, then deposits at the foot of slopes. Valleys join downstream and never cross.
8. **Replace cliffs with meshes.** A heightfield holds one height per point, so slopes over about 60 degrees stretch their texture and overhangs are impossible.
9. **Derive masks from geometry**: slope for rock, flow accumulation for wet soil, height and aspect for snow, concavity for scree. Painted masks come last, as correction.

## Pitfalls

- **Vertical exaggeration of 2x feels right in a top view and wrong on foot.** Judge from 1.7 m above ground with a person and a tree in shot.
- **Noise with the same roughness everywhere** is the bumpy-blanket look. Real terrain is rough on ridges and smooth on floodplains.
- **Tiled textures show a grid from the air.** Blend two scales of the same material and vary by macro colour.
- **Adjacent tiles must share their border row of samples.** Two 1009-vertex tiles span 2,017 vertices, not 2,018.
- **JPEG heightmaps** add 8x8 block ripples that turn into visible bumps.
- **Elevation products may be surface models**, which include treetops and roofs. Look for a terrain model if the ground is needed bare.

## Verify

- Sample five known points and compare with a map; errors stay within the source's stated accuracy.
- Plot a cross-section. Its steepest slopes match the real landform: loose scree rests near 30-37 degrees.
- Render from ground level looking up a valley, from a ridge, straight down and at a grazing sunrise angle. Low light exposes terraces that noon hides.
- Pour simulated water on it, or draw flow lines: streams reach the edge or a lake and do not stop mid-slope.

## References

- [Unreal landscape technical guide](https://dev.epicgames.com/documentation/en-us/unreal-engine/landscape-technical-guide-in-unreal-engine)
- [Blender Displace modifier](https://docs.blender.org/manual/en/latest/modeling/modifiers/deform/displace.html)
- [Blender image colour spaces](https://docs.blender.org/manual/en/latest/render/color_management/color_spaces.html)
