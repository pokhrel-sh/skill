---
name: optimize-postgis-spatial-queries
description: Speed up slow PostGIS joins, radius searches, nearest-neighbour lookups and point-in-polygon queries using plans and geometry-aware rewrites. Use when ST_Intersects or ST_DWithin takes seconds despite a GiST index, when EXPLAIN shows a Seq Scan on a spatial join, or when "closest N" sorts the whole table.
license: MIT
metadata:
  subcategory: databases
  technologies: postgresql, postgis
  stage: optimize
  level: senior
  environment: database
  tools: psql, explain analyze
  outputs: before and after plans, rewritten queries, index changes
  related: design-postgis-schemas-and-indexes, read-postgresql-query-plans, repair-invalid-geometries, index-locations-with-h3-or-s2, implement-geofencing-at-scale
  version: '1.0'
  provenance: original
---

# Optimize PostGIS spatial queries

End state: the plan uses the bounding-box index first, exact tests run on few vertices, and the improvement is shown with buffers and timing on warm and cold cache.

## Workflow

1. Capture `EXPLAIN (ANALYZE, BUFFERS)` and find the ratio between rows returned by the index and rows kept. "Rows Removed by Filter" on the spatial node means bounding boxes are poor stand-ins for the shapes.
2. Check the obvious three: matching SRIDs, no function wrapped around the indexed column, and fresh `ANALYZE`.
3. Rewrite according to the table below.
4. If exact tests dominate, reduce vertices, not rows.
5. Re-measure with the same parameters, including the densest area. Average locations hide the slow ones.

## Decisions

| Symptom | Rewrite |
|---|---|
| `ST_Distance(a, b) < r` | `ST_DWithin(a, b, r)`; only the second can use the index |
| `ST_Intersects(p, ST_Buffer(q, r))` | `ST_DWithin(p, q, r)`; no polygon is built and the circle is exact |
| `ORDER BY ST_Distance(...) LIMIT n` | `ORDER BY geom <-> ref LIMIT n` |
| Nearest facility for every row | `CROSS JOIN LATERAL (... ORDER BY f.geom <-> t.geom LIMIT 1)` |
| Country-sized polygons against points | Join to `ST_Subdivide(geom)` pieces, 256 vertices by default |
| `ST_Transform(geom, x)` in the predicate | Transform the constant instead, or index the expression |
| Intersection areas computed for contained shapes | `CASE WHEN ST_CoveredBy(a, b) THEN a ELSE ST_Intersection(a, b) END` |

```sql
CREATE TABLE country_piece AS
SELECT id AS country_id, ST_Subdivide(geom) AS geom FROM country;
CREATE INDEX ON country_piece USING gist (geom);
ANALYZE country_piece;

SELECT DISTINCT ON (p.id) p.id, c.country_id
FROM gps_point p JOIN country_piece c ON ST_Intersects(c.geom, p.geom)
ORDER BY p.id, c.country_id;
```

## Pitfalls

- **Subdivided joins duplicate rows.** A point on an internal cut matches two pieces; without `DISTINCT` counts drift upwards by a handful of rows, which looks like bad data.
- **`<->` uses the index only when one side is constant for the scan.** Two columns in one flat query sort the full join; `LATERAL` makes the outer row the constant.
- **`ST_Contains` rejects points on the boundary.** Shared borders then lose points from both neighbours. Use `ST_Covers`, or `ST_Intersects` with a tie-break.
- **An `OR` across two spatial columns** defeats the index more often than expected. Split it into `UNION` branches.
- **JIT compilation adds fixed cost.** PostGIS functions have high planner costs, so short queries can cross `jit_above_cost`. If EXPLAIN shows a large JIT section, compare with `SET jit = off`.
- **`ST_Union` of thousands of shapes in one row** may be memory bound. Dissolve in groups, or use `ST_CoverageUnion` when inputs are edge matched.
- **A viewport query spanning the antimeridian** needs two envelopes. One wide envelope covers the entire world and is slow as well as wrong.

## Verify

- Same row count and same key set as the old query on a full comparison, allowing only explained boundary cases.
- Shared buffers read fall together with time. Less time with equal buffers is usually only a warmer cache.
- Test a polygon with holes, an empty geometry and a point exactly on a border.
- Under concurrent load, watch CPU: exact geometry tests are CPU bound, so single-query speed-ups through parallel workers may vanish.

## References

- [PostGIS: spatial queries and index use](https://postgis.net/docs/using_postgis_query.html)
- [PostGIS: nearest-neighbour operator](https://postgis.net/docs/geometry_distance_knn.html)
- [PostgreSQL: JIT configuration](https://www.postgresql.org/docs/current/jit-decision.html)
