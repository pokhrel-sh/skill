---
name: extract-data-from-openstreetmap
description: Get roads, buildings, places and boundaries out of OpenStreetMap with osmium, Overpass or osm2pgsql, with correct polygons, tags, updates and ODbL compliance. Use when Overpass returns 429, 504 or 406, buildings with courtyards are missing, relations arrive incomplete, or legal asks about attribution and share-alike.
license: MIT
metadata:
  subcategory: analysis
  technologies: openstreetmap, osmium, overpass, osm2pgsql
  stage: implement
  level: mid
  environment: any
  tools: osmium, osm2pgsql, curl
  outputs: extraction script, tag mapping, freshness and licence record
  related: build-routing-with-osrm-or-valhalla, build-vector-tiles-with-tippecanoe, build-geospatial-etl-with-gdal, audit-software-license-compliance
  version: '1.0'
  provenance: original
---

# Extract data from OpenStreetMap

End state: the extract is reproducible from a dated planet or regional file, geometry is assembled completely, and the licence obligations are recorded beside the data.

## Decisions

| Need | Use |
|---|---|
| A few thousand objects once, or exploring tags | Overpass API |
| A city or country in bulk, repeated builds | Regional `.osm.pbf` with osmium |
| A database kept up to date | osm2pgsql with flex output and `osm2pgsql-replication` |
| Oceans and land polygons | Preprocessed files from osmdata.openstreetmap.de; extracts hold coastline fragments only |

## Workflow

1. **Learn the tagging** on Taginfo and the wiki for your region before filtering. Cafes appear as nodes and as building areas, so ask for `nwr` (nodes, ways, relations).
2. **Filter and export offline:**

   ```bash
   osmium extract --strategy smart --bbox 2.25,48.81,2.42,48.91 region.osm.pbf -o city.osm.pbf
   osmium tags-filter city.osm.pbf nwr/amenity=cafe -o cafes.osm.pbf
   osmium export cafes.osm.pbf --add-unique-id=type_id -f geojsonseq -o cafes.geojsonl
   osmium tags-filter city.osm.pbf wr/building -o buildings.osm.pbf
   osmium export buildings.osm.pbf --geometry-types=polygon -o buildings.geojson
   ```

3. **Or query Overpass** with limits and a narrow box:

   ```text
   [out:json][timeout:60][maxsize:268435456];
   nwr["amenity"="cafe"](48.81,2.25,48.91,2.42);
   out center tags;
   ```

4. **Record** the source URL, the file timestamp (`osmium fileinfo -e`) and the filter with the output.
5. **Normalise tags into your schema** through an explicit mapping, and count the values that fall outside it.

## Pitfalls

- **Box order differs.** Overpass wants south, west, north, east. Osmium wants west, south, east, north. The wrong order often returns an empty result with status 200.
- **Overpass answers 406 to anonymous default clients.** Send a descriptive `User-Agent`. 429 means your slots are in use, 504 an overloaded server: back off and cache instead of retrying in parallel.
- **An Overpass timeout can come with status 200** and a `remark` field in otherwise valid JSON. Check for `remark` before trusting counts.
- **The default osmium strategy, `complete_ways`, leaves big multipolygons incomplete.** `smart` completes them. Without it, lakes and courtyard buildings disappear at export.
- **A closed way is ambiguous.** `area=yes`, or tags such as `building`, make it a polygon, while a closed `highway` is usually a loop. Exporters use rule lists, so inspect roundabouts and squares.
- **Node and way ids overlap**, so a key needs type and id together. Ids also change when mappers redraw objects; do not treat them as permanent.
- **`maxspeed` and `height` are free text**: `30 mph`, `RO:urban`, `12'`. Parse units and keep unparsed originals.
- **ODbL has two duties.** Show "OpenStreetMap contributors" attribution, and offer a publicly used derived database under ODbL. Mixing proprietary points into an OSM-derived table can trigger the second. Get legal advice for that design.

## Verify

- Compare counts with Overpass `out count;` for one small area, and explain differences by date.
- Overlay 20 multipolygon buildings and one large lake on imagery.
- Check that density does not stop at the extract boundary by plotting features near the edge.
- After an update cycle, confirm that a known recent edit arrived and a known deletion is gone.

## References

- [osmium extract manual](https://docs.osmcode.org/osmium/latest/osmium-extract.html)
- [osmium tags-filter manual](https://docs.osmcode.org/osmium/latest/osmium-tags-filter.html)
- [Overpass QL](https://wiki.openstreetmap.org/wiki/Overpass_API/Overpass_QL)
- [OpenStreetMap copyright and licence](https://www.openstreetmap.org/copyright)
