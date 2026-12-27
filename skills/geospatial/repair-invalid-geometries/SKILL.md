---
name: repair-invalid-geometries
description: Find, repair and prevent invalid polygons and broken coverages without losing area. Use when you see "TopologyException", "side location conflict", "Self-intersection", "Ring Self-intersection", when buffer(0) makes shapes disappear, or when neighbouring parcels have slivers and overlaps.
license: MIT
metadata:
  subcategory: foundations
  technologies: postgis, geos, shapely, gdal
  stage: maintain
  level: mid
  environment: any
  tools: psql, ogr2ogr, python
  outputs: invalidity report, repaired layer, before and after area comparison, validity constraint
  related: optimize-postgis-spatial-queries, build-geospatial-etl-with-gdal, build-vector-tiles-with-tippecanoe, compute-distances-and-areas-correctly
  version: '1.0'
  provenance: original
---

# Repair invalid geometries

End state: every polygon is valid, each repair is explained by a reason and an area change, and new invalid rows are refused at load time.

## Workflow

1. **Measure before changing anything**, and keep the original column.

   ```sql
   SELECT id, reason(d), ST_AsText(location(d))
   FROM (SELECT id, ST_IsValidDetail(geom) AS d FROM parcels) s
   WHERE NOT valid(d);
   ```

2. **Classify by reason.** Self-intersections need a rebuild. "Too few points" and collapsed rings are usually rounding damage from an earlier export. Fix the exporter as well.
3. **Repair with the structure method.** The default is `linework`.

   ```sql
   ALTER TABLE parcels ADD COLUMN geom_fixed geometry(MultiPolygon, 4326);
   UPDATE parcels
   SET geom_fixed = ST_Multi(ST_CollectionExtract(
         ST_MakeValid(geom, 'method=structure keepcollapsed=false'), 3))
   WHERE NOT ST_IsValid(geom);
   ```

4. **Compare areas per row** and review every change above a threshold, for example 0.1%, by eye. Repair is an interpretation of broken input, not a recovery of truth.
5. **Reduce precision last, then validate again.** Rounding with `ST_SnapToGrid` can create new self-intersections; `ST_ReducePrecision` returns valid output.
6. **Guard the table** with `CHECK (ST_IsValid(geom))`, added as `NOT VALID` and validated afterwards on large tables.

## Decisions

| Tool | What it does with a hole that touches or overlaps the shell |
|---|---|
| `ST_MakeValid` linework | Keeps all vertices; may fill the hole and return a GeometryCollection with stray lines |
| `ST_MakeValid` structure | Unions shells, subtracts holes, drops collapsed parts; normally matches intent |
| `buffer(0)` | Follows winding; can discard one lobe of a bow-tie with no error |

For shared borders, individually valid polygons are not enough. Test with `ST_CoverageInvalidEdges` (PostGIS 3.4+, GEOS 3.12+) and repair with the window function `ST_CoverageClean` (PostGIS 3.6+, GEOS 3.14+), which snaps edges, merges overlaps and closes gaps up to `gapMaximumWidth`. On older versions use PostGIS topology or GRASS `v.clean`.

## Pitfalls

- **`buffer(0)` is still widely recommended.** On the bow-tie (0 0, 2 2, 2 0, 0 2) it returns one triangle of two: half the area is gone and the result is valid, so later checks pass.
- **`ST_MakeValid` may change the type.** Inserting a GeometryCollection into a `MultiPolygon` column fails, or worse, a generic `geometry` column accepts it and tile builds drop it.
- **The error names the wrong culprit.** A TopologyException raised in an overlay can come from two valid inputs with nearly coincident edges. Pass `gridSize` to `ST_Intersection`, `ST_Union` or `ST_Difference` (GEOS 3.9+) for the snap-rounding engine.
- **Winding order is not validity.** `ST_IsValid` ignores it, but d3-geo expects the opposite of RFC 7946 and paints the whole globe except your polygon. Set it with `ST_ForcePolygonCCW` or `ST_ForcePolygonCW` for the consumer.
- **Repairing one neighbour opens slivers** along the shared border. Clean coverages as a set.
- **Reprojection can invalidate** previously valid shapes near projection limits, so run the check in the CRS where the overlay happens.

## Verify

- Zero rows from step 1 on the repaired column, and no geometry types other than the declared one.
- Total area before and after agrees within tolerance; list the ten largest changes with their reasons.
- For coverages, compare the sum of areas with the area of `ST_Union`. A surplus means overlaps.
- Re-run the overlay that failed on the full table, not only on the row that was reported.

## References

- [PostGIS: ST_MakeValid](https://postgis.net/docs/ST_MakeValid.html)
- [PostGIS: ST_CoverageClean](https://postgis.net/docs/ST_CoverageClean.html)
- [Shapely: make_valid](https://shapely.readthedocs.io/en/stable/reference/shapely.make_valid.html)
