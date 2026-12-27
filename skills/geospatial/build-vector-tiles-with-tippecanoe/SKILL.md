---
name: build-vector-tiles-with-tippecanoe
description: Turn GeoJSON, FlatGeobuf or PostGIS data into vector tilesets with sensible zooms, sizes and no silently missing features. Use when points vanish as you zoom out, tippecanoe reports a tile over 500K or 200,000 features, polygons show gaps between neighbours, or hover state fails because ids are absent.
license: MIT
metadata:
  subcategory: maps
  technologies: tippecanoe, mvt, pmtiles, geojson
  stage: implement
  level: mid
  environment: any
  tools: tippecanoe, tile-join, tippecanoe-decode
  outputs: build command, tileset, per-zoom size and feature report
  related: serve-maps-with-pmtiles, build-maplibre-applications, design-map-styles-and-cartography, build-geospatial-etl-with-gdal
  version: '1.0'
  provenance: original
---

# Build vector tiles with tippecanoe

End state: each zoom shows an intentional subset of the data, no tile exceeds the size budget, and the build can be repeated from source.

## Workflow

1. **Use the maintained fork, `felt/tippecanoe`.** It writes `.pmtiles` directly; the original Mapbox repository does not.
2. **Prepare input** as WGS 84, one feature per line, or FlatGeobuf. `-P` parses line-delimited GeoJSON in parallel. `-s` accepts only EPSG:4326 and EPSG:3857, so reproject anything else first.
3. **Drop unused attributes** with `-y` for each one you keep. Attribute text is often most of a tile.
4. **Choose the reduction strategy by geometry:**

   ```bash
   # points where a sample is acceptable
   tippecanoe -o trees.pmtiles -l trees -zg --drop-densest-as-needed \
     --extend-zooms-if-still-dropping -y species -P trees.geojsonl

   # points where totals must remain true
   tippecanoe -o cities.pmtiles -l cities -zg -r1 --cluster-distance=10 \
     --accumulate-attribute=POP_MAX:sum cities.geojsonl

   # polygons that share borders
   tippecanoe -o counties.pmtiles -l counties -zg --coalesce-densest-as-needed \
     --no-simplification-of-shared-nodes --extend-zooms-if-still-dropping counties.geojsonl
   ```

5. **Split overview and detail** when one setting cannot serve both: build `-z5` from generalised data and `-Z6` from full data, then merge with `tile-join`.

## Pitfalls

- **Points thin out even when tiles are small.** The default drop rate is 2.5 per zoom below the base zoom, before any size limit applies. `-r1` turns it off.
- **`-zg` guesses the maximum zoom from feature spacing**, so new data can change it between builds and break a style that hard-codes `maxzoom`. Pin `-z` once you have chosen.
- **The default maximum is zoom 14.** The renderer overzooms beyond it, so larger values mostly multiply the build size. Raise it only if vertices visibly wobble at street level.
- **The 500K limit is on compressed bytes.** Removing it with `-pk` moves the cost to parsing on phones.
- **`-pd` drops features per tile**, which leaves visible density steps at tile edges. The `-as-needed` options decide per zoom.
- **Feature state needs feature ids.** `--generate-ids` values may change between runs, so do not persist them. Use `--use-attribute-for-id=NAME`, with `-aI` if the attribute is a numeric string.
- **Numbers that arrive as strings** break data-driven styles without an error. Coerce with `-T population:int`.
- **Wide lines and large icons are cut at tile edges** because the buffer is 5 units of a 256-unit tile. Raise it with `-b`.
- **Neighbouring polygons separate** when each is simplified alone; `-pn` keeps the shared nodes. It has no effect together with `--coalesce`.

## Verify

- `tippecanoe-decode trees.pmtiles Z X Y` on the densest tile at three zooms; compare feature counts with the source and explain the difference.
- Sum the accumulated attribute over one zoom 0 tile and compare it with the source total.
- Open the archive in the PMTiles viewer, pan across tile edges and look for cut labels, seams and missing small polygons.
- Fail the build when any tile passes the agreed budget. Do not only log it.

## References

- [tippecanoe README](https://github.com/felt/tippecanoe#readme)
- [Mapbox Vector Tile specification](https://github.com/mapbox/vector-tile-spec/blob/master/2.1/README.md)
