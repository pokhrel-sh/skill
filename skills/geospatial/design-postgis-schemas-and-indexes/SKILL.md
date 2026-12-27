---
name: design-postgis-schemas-and-indexes
description: Design PostGIS tables, column types, SRIDs, constraints and GiST, SP-GiST or BRIN indexes for the queries you actually run. Use when creating spatial tables, choosing geometry or geography, hitting "Geometry SRID does not match column SRID", or indexing billions of points. Not for tuning an existing slow query; see optimize-postgis-spatial-queries.
license: MIT
metadata:
  subcategory: databases
  technologies: postgresql, postgis
  stage: design
  level: mid
  environment: database
  tools: psql
  outputs: DDL migration, index plan, load procedure
  related: optimize-postgis-spatial-queries, design-postgresql-indexes, partition-large-postgresql-tables, index-locations-with-h3-or-s2, choose-coordinate-reference-systems
  version: '1.0'
  provenance: original
---

# Design PostGIS schemas and indexes

End state: columns reject wrong types and SRIDs, each frequent spatial predicate has one index that serves it, and bulk loads finish without indexing row by row.

## Discover

- List the predicates with their units and typical radius. The type choice follows from them.
- `SELECT PostGIS_Full_Version();` shows PostGIS, GEOS and PROJ versions; functions such as the coverage family depend on GEOS, not only on PostGIS.
- Count vertices: `SELECT percentile_disc(array[0.5,0.99,1]) WITHIN GROUP (ORDER BY ST_NPoints(geom)) FROM zones;`. A few 100,000-vertex polygons shape the design more than the row count.

## Workflow

1. **Declare type and SRID in the column.** A bare `geometry` column accepts any mix.

   ```sql
   CREATE TABLE store (
     id     bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
     tenant bigint NOT NULL,
     geog   geography(Point, 4326) NOT NULL
   );
   CREATE TABLE zone (
     id   bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
     geom geometry(MultiPolygon, 4326) NOT NULL CHECK (ST_IsValid(geom)),
     geom_3857 geometry(MultiPolygon, 3857)
       GENERATED ALWAYS AS (ST_Transform(geom, 3857)) STORED
   );
   ```

2. **Load first, index afterwards**, then run `VACUUM ANALYZE`. Without statistics the planner guesses spatial selectivity badly.
3. **Keep heavy polygons out of the hot path.** Store the authoritative shape, plus a side table of `ST_Subdivide` pieces that carries the parent id and the index.
4. **Order rows spatially** for large read-mostly tables: insert `ORDER BY geom` (Hilbert order since PostGIS 3) or `CLUSTER` on the GiST index. `CLUSTER` takes an exclusive lock and does not maintain itself.

## Decisions

| Question | Choice |
|---|---|
| Distances in metres across large extents | `geography`; fewer functions and slower maths |
| One region, heavy overlay work | `geometry` in the local projected CRS |
| Tiles served from the database | Stored or indexed 3857 geometry |
| General polygons and lines | GiST |
| Points or non-overlapping shapes | Try SP-GiST and compare size and timing with GiST |
| Append-only points already in spatial order | BRIN with `brin_geometry_inclusion_ops_2d` |
| Filter by tenant and location together | `btree_gist` extension, `USING gist (tenant, geom)` |
| Z or M in the predicate | `gist_geometry_ops_nd` with the `&&&` operator |

## Pitfalls

- **The default GiST operator class is 2D.** Three-dimensional box queries use it only for X and Y.
- **BRIN on unsorted data scans everything.** It is lossy and does not serve `<->` nearest-neighbour ordering, so it cannot replace GiST for "closest 10".
- **An index on `geom` does not help `geom::geography` or `ST_Transform(geom, 3857)`.** Each expression needs its own index, written exactly as the query writes it.
- **Upgrading PROJ or its grids can change stored transforms.** Generated columns and expression indexes keep the old numbers; rebuild them after such an upgrade.
- **"Operation on mixed SRID geometries"** usually means a literal made without an SRID. Build points with `ST_SetSRID(ST_MakePoint(lon, lat), 4326)` or `ST_Point(lon, lat, 4326)` (PostGIS 3.2+), longitude first.
- **TOAST compression costs CPU on large shapes.** `ALTER TABLE zone ALTER COLUMN geom SET STORAGE EXTERNAL` avoids decompression, only for rows written afterwards.

## Verify

- Insert a wrong SRID, a LineString and a bow-tie into `zone`; all three must fail.
- `EXPLAIN (ANALYZE, BUFFERS)` on each listed predicate names the intended index.
- Compare `pg_relation_size` of index candidates on a real sample before choosing.

## Rollback

New geometry columns and `CREATE INDEX CONCURRENTLY` are additive. Drop the old column only after readers have moved and a comparison query shows no differences.

## References

- [PostGIS: spatial indexes](https://postgis.net/docs/using_postgis_dbmanagement.html#idx-spatial-indexes)
- [PostGIS: performance tips](https://postgis.net/docs/performance_tips.html)
- [PostGIS: ST_Subdivide](https://postgis.net/docs/ST_Subdivide.html)
