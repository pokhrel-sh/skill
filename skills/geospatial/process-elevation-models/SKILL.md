---
name: process-elevation-models
description: Derive slope, hillshade, contours, watersheds and viewsheds from DEMs with correct units, vertical datum and void handling. Use when hillshade looks flat or black, slope is near 90 degrees everywhere, heights differ by tens of metres from GPS, contours show staircases, or streams end in the middle of a hill.
license: MIT
metadata:
  subcategory: analysis
  technologies: gdal, whitebox, rasterio
  stage: implement
  level: mid
  environment: any
  tools: gdaldem, gdalwarp, gdal_contour, gdal_viewshed
  outputs: cleaned DEM, terrain derivatives, vertical-datum record
  related: process-satellite-imagery, choose-coordinate-reference-systems, serve-raster-tiles-and-cogs, model-terrain-and-landscapes
  version: '1.0'
  provenance: original
---

# Process elevation models

End state: the DEM has a known surface type, vertical datum and unit, and derivatives are computed on a metric grid from un-quantised values.

## Discover

- **Which surface?** Copernicus GLO-30 and SRTM are surface models that include canopy and buildings. Lidar products usually offer bare earth. Runoff on a surface model flows around treetops.
- **Which vertical datum?** GNSS receivers often give ellipsoidal height; maps give heights above a geoid. The gap runs from about -106 m to +85 m around the globe, and is a smooth offset, which is why it looks like a calibration error.
- **Type and nodata:** `gdalinfo -stats dem.tif`. A minimum of -9999 or -32768 means nodata is not declared, and every derivative next to it will be wrong.

## Workflow

1. Mosaic with a VRT, then reproject to a metric CRS in one step: `gdalbuildvrt dem.vrt tiles/*.tif && gdalwarp -t_srs EPSG:32632 -tr 30 30 -r bilinear -dstnodata -9999 dem.vrt dem_utm.tif`.
2. Fill small voids with `gdal_fillnodata.py -md 10`; leave big ones as nodata and say so.
3. Convert vertical datums with a grid-based compound transform, or state clearly that heights remain orthometric.
4. Compute derivatives:

   ```bash
   gdaldem slope dem_utm.tif slope.tif -compute_edges
   gdaldem hillshade dem_utm.tif hs.tif -multidirectional -compute_edges
   gdal_contour -a elev -i 10 dem_smooth.tif contours.gpkg
   gdal_viewshed -ox "$X" -oy "$Y" -oz 2 -md 20000 dem_utm.tif view.tif
   ```

5. For hydrology, breach depressions first and fill the remainder, then compute flow direction, accumulation and streams, in that order. Filling alone creates large artificial flats behind road embankments.

## Pitfalls

- **Slope on degrees.** With horizontal degrees and vertical metres, all terrain becomes cliffs. Recent GDAL infers the scale from the CRS; older versions need `-s 111120`, which is right only near the equator. Reprojecting avoids the question.
- **Nearest-neighbour warping leaves ridges** in regular stripes that appear only in the hillshade. Use bilinear or cubic for elevation.
- **Whole-metre DEMs give terraces** on gentle ground: slope alternates between 0 and a fixed value. Keep float data, or smooth lightly before slope and contours.
- **Resolution changes slope.** Mean slope drops as cells grow, so thresholds taken from a 1 m study do not hold at 30 m.
- **Clip after deriving.** Filling, flow accumulation and viewsheds need terrain outside the study area; cutting first severs upstream catchments.
- **Long viewsheds need Earth curvature.** At 20 km the drop is about 30 m before refraction. Check the `-cc` coefficient in the version used.
- **RGB-encoded terrain tiles are numbers, not colour.** Lossy compression or averaging the encoded bytes yields spikes of thousands of metres.

## Verify

- Look at the hillshade at full resolution. Stripes, seams between tiles and pits are obvious there and invisible in the elevation raster.
- Sample the DEM at survey benchmarks and report bias and RMSE; a constant bias points to the vertical datum.
- Overlay derived streams on mapped rivers and check catchment area against a published gauge.
- On a synthetic plane of known gradient, the pipeline must return that slope everywhere except the edge.

## References

- [GDAL: gdaldem](https://gdal.org/en/stable/programs/gdaldem.html)
- [GDAL: gdal_viewshed](https://gdal.org/en/stable/programs/gdal_viewshed.html)
- [Copernicus DEM on AWS](https://registry.opendata.aws/copernicus-dem/)
