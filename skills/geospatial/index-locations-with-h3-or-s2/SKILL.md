---
name: index-locations-with-h3-or-s2
description: Bucket, join and aggregate locations with H3 or S2 cell identifiers, choosing resolution, containment mode and storage type. Use when building heatmaps, surge zones or proximity keys in a store without spatial indexes, when small polygons return zero cells, or when code breaks on geo_to_h3 after moving to H3 v4.
license: MIT
metadata:
  subcategory: databases
  technologies: h3, s2, postgresql, duckdb
  stage: design
  level: mid
  environment: any
  tools: h3 library, s2 library
  outputs: cell scheme decision, resolution table, conversion helpers, boundary tests
  related: implement-geofencing-at-scale, design-postgis-schemas-and-indexes, analyze-spatial-clusters-and-statistics, partition-and-cluster-datasets
  version: '1.0'
  provenance: original
---

# Index locations with H3 or S2

End state: cells are used for grouping and candidate selection, exact tests still decide edges, and every service agrees on resolution, coordinate order and id type.

## Decisions

| Need | Choose |
|---|---|
| Smooth neighbour analysis, heatmaps, flows | H3: six equidistant neighbours, `grid_disk` |
| Exact roll-up and range scans over a key | S2: children nest exactly, and a parent covers one contiguous id range |
| Exact polygon predicates in one database | Neither; use a spatial index |
| Uniform area comparison worldwide | Neither directly; normalise by `cell_area` |

## Workflow

1. **Choose resolution from the question.** H3 resolution 9 has an average edge near 200 m and area near 0.105 km2; each step changes area by about 7. Pick the coarsest cell that still separates the decisions you make.
2. **Convert at the edge of the system.** H3 takes latitude first, GeoJSON longitude first. Wrap the call once and test it.

   ```python
   import h3

   def cell_from_geojson_point(coords, res=9):
       lon, lat = coords[:2]
       return h3.latlng_to_cell(lat, lon, res)

   def cells_touching(polygon, res=9):
       return h3.h3shape_to_cells_experimental(polygon, res, contain="overlap")
   ```

3. **Query in two stages.** Collect `grid_disk(cell, k)` candidates, then filter by true distance.
4. **Store as 64-bit integers** in databases and as strings in JSON.
5. **Compact only for storage** with `compact_cells`; expand to one resolution before joining.

## Pitfalls

- **Polygon fill keeps cells whose centre is inside.** A building-sized polygon at resolution 9 returns an empty list. Use the `overlap` mode when nothing may be missed and `full` when cells must lie inside.
- **H3 children do not nest exactly.** The seven children leave about 7% of the parent uncovered and spill the same amount outside. Rolling fine cells up to a parent therefore disagrees with indexing the raw points at the parent resolution. Always derive coarse cells one way.
- **Cells differ in area.** At resolution 3 the largest hexagon is nearly twice the smallest, so raw counts per cell are not densities.
- **Twelve pentagons per resolution** have five neighbours. They sit mostly over water, but fixed "k-ring has 3k(k+1)+1 cells" arithmetic fails there.
- **JavaScript numbers lose the low bits** of 64-bit ids. S2 ids can also exceed a signed `bigint`; store the same bits as signed and convert on read, and do range scans in one consistent interpretation.
- **v3 and v4 names do not mix.** `geo_to_h3` became `latlng_to_cell` and `k_ring` became `grid_disk`. Ids themselves are unchanged, so no data migration is required.
- **Neighbour distance is not radius.** Points in adjacent cells can be metres or two cell diameters apart.

## Verify

- Property test: for random points and radii, the two-stage search returns exactly what a brute-force distance filter returns, including near a pentagon and across the antimeridian.
- Round-trip ids through every serialisation layer and compare bits.
- Total events are equal before and after aggregation at every resolution you publish.
- Render one filled polygon over its outline and look at the border cells.

## References

- [H3: API reference, regions](https://h3geo.org/docs/api/regions)
- [H3: cell statistics by resolution](https://h3geo.org/docs/core-library/restable)
- [H3: v3 to v4 migration](https://h3geo.org/docs/library/migrating-3.x)
- [S2 cell hierarchy](https://s2geometry.io/devguide/s2cell_hierarchy)
