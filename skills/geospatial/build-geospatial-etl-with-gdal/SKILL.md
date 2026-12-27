---
name: build-geospatial-etl-with-gdal
description: Build repeatable vector and raster conversion pipelines with GDAL and ogr2ogr, from messy source files to PostGIS or GeoParquet. Use when a load is slow, field names are cut to 10 characters, accents break, "Geometry type (MultiPolygon) does not match column type (Polygon)" appears, or rows go missing without an error.
license: MIT
metadata:
  subcategory: analysis
  technologies: gdal, postgis, geoparquet, geopackage
  stage: implement
  level: mid
  environment: any
  tools: ogr2ogr, ogrinfo, gdal
  outputs: load script, staging schema, reconciliation report
  related: repair-invalid-geometries, choose-coordinate-reference-systems, design-postgis-schemas-and-indexes, extract-data-from-openstreetmap, move-large-datasets-between-stores
  version: '1.0'
  provenance: original
---

# Build geospatial ETL with GDAL

End state: one command rebuilds the target from source, row counts and extents reconcile, and readers never see a half-loaded table.

## Workflow

1. **Profile the source**: `ogrinfo -so -al source.shp` for CRS, geometry type, count, extent and encoding. Save this output with each delivery and compare it with the previous one; suppliers alter schemas without notice.
2. **Load into a staging table** with everything explicit:

   ```bash
   export PG_USE_COPY=YES
   ogr2ogr -f PostgreSQL "PG:service=gis" parcels_2026.shp \
     -nln staging.parcels -overwrite \
     -s_srs EPSG:2249 -t_srs EPSG:4326 \
     -nlt PROMOTE_TO_MULTI -dim XY -makevalid \
     -lco GEOMETRY_NAME=geom -lco FID=gid -lco SPATIAL_INDEX=NONE \
     -oo ENCODING=CP1252
   ```

3. **Test staging** with SQL: count, null and empty geometries, validity, extent inside the expected region, unique business key.
4. **Publish by rename** in one transaction, after building the index and running `ANALYZE`.
5. **Keep raw deliveries unchanged** with a checksum, so that any version can be rebuilt.

## Decisions

| Target | Notes |
|---|---|
| GeoPackage | Best general exchange file: long names, UTF-8, several layers |
| GeoParquet | Analytics; add `-lco SORT_BY_BBOX=YES` so that row groups can be skipped by area |
| FlatGeobuf | Streaming with a spatial index over HTTP |
| GeoJSON | Web interchange; add `-lco RFC7946=YES` for WGS 84, winding and 7 decimals |
| Shapefile | Only on demand: 10-character names, 254-character text, 2 GB per file, no nulls or date-times |

GDAL 3.11 introduced the unified `gdal` command, for example `gdal vector pipeline`. It is good for new chains, but pin the version, because options are still being added.

## Pitfalls

- **`-skipfailures` loses rows and forces one transaction per row.** It turns errors into missing data and a fast load into hours. Fix the cause, or route bad rows to a reject table.
- **COPY is default only for tables created in the same run.** Appends use INSERT unless `PG_USE_COPY=YES`; behind PgPool-II, keep it at NO.
- **Mixed Polygon and MultiPolygon** are normal in shapefiles. Without `PROMOTE_TO_MULTI` the load stops at the first multi-part feature, perhaps an hour in.
- **`-a_srs` only labels.** Use `-s_srs` with `-t_srs` for a source whose `.prj` is missing.
- **Column names are laundered** to lower case with symbols replaced. Two source names can collide after that.
- **Leading zeros vanish** when a CSV code is read with `AUTODETECT_TYPE=YES`, while without it every CSV column arrives as text. State types in a `.csvt` file beside the CSV, or with `-oo OGR_SCHEMA` in recent GDAL.
- **`-append` run twice duplicates everything.** Prefer replacing the staging table, or `-upsert` with a unique key.
- **The last field of a `.dbf` may be padded or truncated** by the sender's tool; compare text lengths with the limit of 254.

## Verify

- Source count equals loaded plus rejected, with zero unexplained difference.
- Sum of areas per region matches the source within tolerance, computed in the same CRS.
- Sample 20 features and view them over imagery; one overlay catches CRS and axis errors that counts cannot.
- Run the job twice; the second run gives the same table.
- Break one input on purpose and confirm that the job exits non-zero and leaves the published table untouched.

## Rollback

Keep the previous table under a dated name for one cycle. Restoring it is a rename.

## References

- [GDAL: ogr2ogr](https://gdal.org/en/stable/programs/ogr2ogr.html)
- [GDAL: PostgreSQL driver](https://gdal.org/en/stable/drivers/vector/pg.html)
- [GDAL: GeoParquet driver](https://gdal.org/en/stable/drivers/vector/parquet.html)
