---
name: process-satellite-imagery
description: Turn Sentinel-2 and Landsat scenes into cloud-masked, comparable reflectance, indices and composites. Use when NDVI jumps after January 2022, values go negative or exceed 1, clouds leak into composites, bands of 10 m and 20 m do not stack, or a model trained on one collection fails on another.
license: MIT
metadata:
  subcategory: analysis
  technologies: sentinel-2, landsat, stac, rasterio, xarray
  stage: implement
  level: senior
  environment: any
  tools: pystac-client, rasterio, gdal
  outputs: scene query, reflectance pipeline, cloud mask, composite
  related: serve-raster-tiles-and-cogs, process-elevation-models, train-semantic-segmentation, build-geospatial-etl-with-gdal
  version: '1.0'
  provenance: original
---

# Process satellite imagery

End state: every pixel is surface reflectance with a documented scale and offset, invalid pixels are masked, and scenes from different dates and sensors can be compared.

## Workflow

1. **Search by metadata, not by file name.** Query a STAC API with area, dates and cloud limit, then read only the needed windows from COGs. Filter on cloud cover loosely; a 60% cloudy scene may be clear over your field.
2. **Convert digital numbers to reflectance per product:**

   | Product | Reflectance |
   |---|---|
   | Sentinel-2 L2A, baseline 04.00 and later (from 25 January 2022) | (DN - 1000) / 10000 |
   | Sentinel-2 L2A, earlier baselines | DN / 10000 |
   | Landsat Collection 2 Level-2 surface reflectance | DN * 0.0000275 - 0.2 |
   | Landsat Collection 2 surface temperature, kelvin | DN * 0.00341802 + 149 |

3. **Mask.** For Sentinel-2, drop SCL classes 0, 1, 3, 8, 9, 10 and, if unwanted, 11 (snow). For Landsat, test `QA_PIXEL` bits 1 to 4: dilated cloud, cirrus, cloud, shadow. Grow the mask by several pixels.
4. **Align grids.** Resample 20 m bands to 10 m bilinearly, the SCL layer with nearest neighbour.
5. **Composite** with a median, or a quality score, over enough clear observations, and store the count of valid observations as an extra band.

```python
import numpy as np

def ndvi(red_dn, nir_dn, offset, scale=1e-4, nodata=0):
    valid = (red_dn != nodata) & (nir_dn != nodata)
    red = (red_dn.astype("float32") + offset) * scale
    nir = (nir_dn.astype("float32") + offset) * scale
    total = nir + red
    return np.where(valid & (total > 0), (nir - red) / np.where(total == 0, 1, total), np.nan)
```

## Pitfalls

- **The offset may already be applied.** In the Element 84 `sentinel-2-l2a` collection, items carry `earthsearch:boa_offset_applied: true`, yet `raster:bands` still declares offset -0.1; using both subtracts it twice. In `sentinel-2-c1-l2a` the offset is still to be applied. Compare one scene in both: they differ by 1,000.
- **Arithmetic in `uint16` wraps around.** `nir - red` over water becomes about 65,000. Cast before subtracting.
- **Ratios hide scale errors, not offset errors.** NDVI without the offset is plausible but compressed towards zero, so nobody notices until dates are compared.
- **Dark pixels turn slightly negative** after correct conversion. Clip for display only; dropping them biases water.
- **Cloud shadow is missed more often than cloud**, and bright roofs are flagged as cloud. Inspect the mask over cities and coasts.
- **Sensors differ.** Bandpasses of Landsat and Sentinel-2 are not the same; use the harmonised HLS product for mixed series.
- **The same ground appears in overlapping MGRS tiles and in reprocessed duplicates.** Remove duplicates by date, tile and baseline before counting observations.
- **Random pixel splits leak.** Neighbouring pixels are nearly copies, so split training data by region and date.

## Verify

- Plot reflectance of a stable target, such as a desert site or a large car park, across the baseline change; no step should remain.
- Assert finite results in [-1, 1] and look at the spread of values over water, bare soil and dense forest.
- View true colour with the mask outline for five scenes, including one with thin cirrus.
- Report the valid-observation count map next to the composite; seams follow its edges.

## References

- [Copernicus: Sentinel-2 processing](https://sentiwiki.copernicus.eu/web/s2-processing)
- [Landsat Collection 2 Level-2: bands and scale factors](https://planetarycomputer.microsoft.com/dataset/landsat-c2-l2)
- [Earth Search STAC API](https://github.com/Element84/earth-search)
