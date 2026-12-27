---
name: build-3d-tiles-city-scenes
description: Stream city models, photogrammetry and point clouds in browsers as OGC 3D Tiles with correct placement, level of detail and per-building metadata. Use when buildings float or sink, tiles pop or never refine, a model lies on its side in CesiumJS, vertices jitter up close, or b3dm assets need moving to 3D Tiles 1.1.
license: MIT
metadata:
  subcategory: analysis
  technologies: 3d-tiles, cesium, gltf, citygml, py3dtiles
  stage: implement
  level: senior
  environment: browser
  tools: 3d-tiles-validator, 3d-tiles-tools, py3dtiles
  outputs: validated tileset, conversion pipeline, visual and performance check
  related: validate-and-repair-gltf-files, compress-gltf-textures-with-ktx2, implement-lod-and-hlod-selection, choose-coordinate-reference-systems, generate-lod-chains
  version: '1.0'
  provenance: original
---

# Build 3D Tiles city scenes

End state: a tileset that validates, sits on the terrain within the accuracy of its source, refines smoothly, and answers "which building is this?" on click.

## Workflow

1. **Inventory the source**: horizontal CRS, vertical datum, unit, up axis, attribute keys. CityGML and CityJSON normally carry a compound CRS; meshes from modelling tools carry none.
2. **Convert heights to the WGS 84 ellipsoid.** 3D Tiles and Cesium use ellipsoidal height, while city data uses geoid height. The geoid separation is tens of metres in many places, which is the usual reason for floating buildings.
3. **Localise coordinates.** Subtract a local origin and place it back with a tile `transform` into Earth-centred coordinates. 32-bit floats have a step of about half a metre at Earth-radius size, seen as vertex jitter.
4. **Write tiles as glTF 2.0 directly** (3D Tiles 1.1). `b3dm`, `i3dm` and `pnts` are legacy formats; `npx 3d-tiles-tools upgrade -i OLD/tileset.json -o NEW` converts existing data.
5. **Attach identity** with `EXT_mesh_features` and `EXT_structural_metadata`, one feature id per building, so that batching does not lose selection.
6. **Compress** geometry with meshopt or Draco and textures with KTX2.
7. **Validate**: `npx 3d-tiles-validator --tilesetFile tileset.json --reportFile report.json`.

## Decisions

| Content | Refinement |
|---|---|
| Photogrammetry mesh with a real simplification chain | `REPLACE` |
| Point clouds, where children add points | `ADD` |
| Buildings, large ones first and small ones later | `ADD` |
| Regular global grids | Implicit tiling, which avoids giant JSON files |

`geometricError` is in metres: the error made if this tile is shown and its children are not. Values must fall down the tree, and leaves use 0. A renderer turns it into screen-space error and refines when that passes its limit, 16 pixels by default in CesiumJS.

## Pitfalls

- **Models lying on their side** come from axis conventions. glTF is Y-up, 3D Tiles is Z-up, and the runtime rotates glTF content automatically. A pre-rotated Z-up mesh is therefore turned twice.
- **Region bounding volumes use radians**, ordered west, south, east, north, minimum height, maximum height. Degrees place the box elsewhere, and the tile never loads.
- **Too-small bounding volumes cause holes** that depend on camera angle, since culled parents hide their children. Compute boxes from final transformed vertices.
- **Guessed geometric errors** give either a full download at once or blobs that never sharpen. Derive them from the simplification tolerance.
- **`transform` scales geometric error too.** A scale of 1,000 for unit conversion multiplies the values.
- **Thousands of tiny tiles are slower than fewer batched ones.** Start with tiles of a few hundred kB up to about 2 MB and measure.
- **Licences travel with the data.** Commercial photorealistic tilesets commonly forbid caching, extraction and derived models.

## Verify

- Compare the base of ten known buildings with terrain or survey height; report mean and spread.
- Fly from regional view to street level on a mid-range laptop and look for popping, gaps and shimmering. A clean validator report says nothing about these.
- With the tileset inspector, record loaded tiles, memory and draw calls at three fixed views.
- Click buildings on both sides of a tile boundary and check their attributes against the source table.

## References

- [3D Tiles specification](https://github.com/CesiumGS/3d-tiles/blob/main/specification/README.adoc)
- [3D Tiles validator](https://github.com/CesiumGS/3d-tiles-validator#readme)
- [CesiumJS: Cesium3DTileset](https://cesium.com/learn/cesiumjs/ref-doc/Cesium3DTileset.html)
- [py3dtiles documentation](https://py3dtiles.org/)
