---
name: serve-raster-tiles-and-cogs
description: Publish imagery and gridded data as Cloud Optimized GeoTIFFs with dynamic or pre-rendered tiles. Use when a large GeoTIFF is slow to open remotely, TiTiler requests take seconds, black borders surround imagery, class rasters show invented values when zoomed out, or tiles must be fetched from S3.
license: MIT
metadata:
  subcategory: maps
  technologies: gdal, cog, titiler, s3
  stage: implement
  level: mid
  environment: object storage, backend service
  tools: gdal_translate, rio-cogeo, titiler, gdalinfo
  outputs: validated COGs, tile endpoint configuration, latency check
  related: process-satellite-imagery, serve-maps-with-pmtiles, build-maplibre-applications, build-geospatial-etl-with-gdal
  version: '1.0'
  provenance: original
---

# Serve raster tiles and COGs

End state: a viewer reaches any zoom with a few range requests, class values are never interpolated, and the tile endpoint reads only sources you allow.

## Decisions

| Situation | Serve as |
|---|---|
| Fixed appearance, public, heavy traffic | Pre-rendered tiles in one PMTiles archive |
| Users change bands, rescaling or colour maps | COG with a dynamic tiler such as TiTiler |
| Many scenes over one area | Mosaic over a STAC search, or build a mosaic COG first |
| Elevation for hillshade in the browser | Terrain-RGB or Terrarium tiles, lossless only |

## Workflow

1. **Convert according to content.** The COG driver's defaults are LZW with no predictor and 512-pixel blocks.

   ```bash
   # photographic RGB
   gdal_translate -of COG -co COMPRESS=JPEG -co QUALITY=85 -co BIGTIFF=IF_SAFER in.tif rgb_cog.tif
   # floating-point or integer measurements
   gdal_translate -of COG -co COMPRESS=ZSTD -co PREDICTOR=YES in.tif dem_cog.tif
   # land cover classes
   gdal_translate -of COG -co COMPRESS=DEFLATE -co OVERVIEW_RESAMPLING=MODE in.tif lc_cog.tif
   ```

2. **Validate** with `rio cogeo validate file.tif`. It checks internal tiling, overviews and the header at the front of the file; a `.tif` with tiles is not necessarily a COG.
3. **Consider `-co TILING_SCHEME=GoogleMapsCompatible`** when all use is Web Mercator. It aligns blocks with tiles and removes per-request warping, at the price of resampling the source once. Keep the original for analysis.
4. **Tune GDAL in the tiler's environment:** `GDAL_DISABLE_READDIR_ON_OPEN=EMPTY_DIR`, `VSI_CACHE=TRUE`, `GDAL_HTTP_MERGE_CONSECUTIVE_RANGES=YES`, `GDAL_HTTP_MULTIPLEX=YES`, `CPL_VSIL_CURL_ALLOWED_EXTENSIONS=.tif`.
5. **Run in the same region as the bucket** and put a CDN in front, with the full query string in the cache key.

## Pitfalls

- **Overviews of class data get averaged.** Unless the raster has a palette, the COG driver builds overviews with CUBIC, so classes 2 and 4 blend into a false 3 at low zoom. Force `MODE` or `NEAREST`.
- **Lossy compression destroys exact nodata.** JPEG turns 0 into 1 or 2 near edges, which shows as black speckle and halos. Carry transparency in a mask band (`gdalwarp -dstalpha`, then the COG driver's internal mask), not in a pixel value.
- **`EMPTY_DIR` hides sidecar files.** External `.ovr` and `.aux.xml` are ignored after this setting; keep overviews and statistics internal.
- **Per-tile automatic rescaling makes a checkerboard.** Pass one fixed `rescale=min,max` for the entire layer.
- **An open `url=` parameter is a server-side request forgery hole.** Restrict it to allowed buckets or map identifiers to paths on the server.
- **Large sources without overviews** decode the full image for a single low-zoom tile and exhaust memory. Refuse them at ingest.
- **16-bit data served as 8-bit PNG** is fine for viewing and useless for analysis. Say so in the API.

## Verify

- `CPL_CURL_VERBOSE=YES gdalinfo /vsicurl/$COG_URL` needs only one or two small range requests to read the header.
- Request a zoom 0, a middle and a deepest tile on a cold process, and record requests, bytes and time for each.
- Compare unique class values in the lowest overview with the source: `gdal_translate -outsize 1% 1%` output must contain no new classes.
- Look at scene edges over a coloured background for halos.

## References

- [GDAL: COG driver](https://gdal.org/en/stable/drivers/raster/cog.html)
- [TiTiler: performance tuning](https://developmentseed.org/titiler/advanced/performance_tuning/)
- [rio-cogeo](https://cogeotiff.github.io/rio-cogeo/)
- [Cloud Optimized GeoTIFF standard](https://docs.ogc.org/is/21-026/21-026.html)
