---
name: choose-coordinate-reference-systems
description: Pick storage, computation and display coordinate reference systems, and get axis order and datum shifts right. Use when points land in the ocean or off Somalia, layers sit 1 to 100 m apart, a transform returns inf, or code mixes EPSG:4326, 3857, UTM and national grids. Not for measuring lengths or areas; see compute-distances-and-areas-correctly.
license: MIT
metadata:
  subcategory: foundations
  technologies: proj, pyproj, gdal, postgis
  stage: design
  level: mid
  environment: any
  tools: projinfo, pyproj, gdalinfo
  outputs: CRS decision table, axis-order policy, control-point tests
  related: compute-distances-and-areas-correctly, build-geospatial-etl-with-gdal, design-postgis-schemas-and-indexes, build-maplibre-applications
  version: '1.0'
  provenance: original
---

# Choose coordinate reference systems

End state: every dataset has a declared CRS, every transform states its axis order, and a surveyed control point round-trips within the accuracy the product needs.

## Discover

- Read the declared CRS, not the file name: `gdalinfo -json`, `gdal vector info`, `SELECT Find_SRID('public','parcels','geom')`. A missing `.prj` means unknown, not WGS 84.
- Look at raw values. Magnitudes under 180 are degrees; six- and seven-digit pairs are projected metres or feet. US State Plane layers exist in metres, international feet and US survey feet.
- Find every place coordinates are swapped by hand. Two compensating swaps hide until one side is fixed.

## Workflow

1. **Separate three roles.** Store in the source CRS or a geographic one, compute in a CRS suited to the measurement, display in Web Mercator (EPSG:3857). One CRS rarely serves all three.
2. **Set one internal axis policy**, normally x = longitude or easting. Convert only at boundaries.

   ```python
   from pyproj import Transformer
   from pyproj.transformer import TransformerGroup

   to_merc = Transformer.from_crs(4326, 3857, always_xy=True)
   x, y = to_merc.transform(-71.06, 42.36)  # lon, lat

   group = TransformerGroup(27700, 4326, always_xy=True)
   assert group.best_available, group.unavailable_operations
   ```

3. **Check which datum operation is used.** `projinfo -s EPSG:27700 -t EPSG:4326 --spatial-test intersects -o PROJ` lists candidates with accuracies and missing grids. Install grids with `projsync`, or set `PROJ_NETWORK=ON`.
4. **Record the epoch** when accuracy below about 2 m matters. "WGS 84" (EPSG:4326) is a datum ensemble, and plates move centimetres per year relative to ITRF-based GNSS output.

## Decisions

| Need | Start with |
|---|---|
| Interchange, GeoJSON | Longitude/latitude, OGC:CRS84 |
| City or county engineering work | The national or state grid |
| Area comparison across a continent | An equal-area CRS such as EPSG:3035 (Europe) or 5070 (contiguous US) |
| Regional work inside one 6 degree zone | UTM; scale is 0.9996 on the central meridian, about 40 cm per km |
| Slippy map tiles | EPSG:3857, for display only |

## Pitfalls

- **EPSG:4326 is officially latitude first.** GDAL 3+ and pyproj follow the authority order unless you set `OAMS_TRADITIONAL_GIS_ORDER` or `always_xy=True`. GeoJSON and PostGIS storage are longitude first; WMS 1.3.0 `BBOX` for EPSG:4326 is latitude first.
- **It is not only 4326.** EPSG:3035 and EPSG:2193 declare northing before easting.
- **Swapping sometimes gives a plausible number.** Feeding (lon, lat) for Boston into a latitude-first transformer returns finite metres in the wrong hemisphere. Longitudes beyond 90 give `inf`, which is the lucky case.
- **PROJ silently falls back when a grid is absent.** Without the OSTN15 grid, British National Grid conversion drops from centimetres to about 2 m, with only a warning in pyproj.
- **Assigning is not reprojecting.** `ST_SetSRID` and `ogr2ogr -a_srs` relabel; `ST_Transform` and `-t_srs` move coordinates.
- **NAD 83 is not WGS 84.** They differ by roughly 1 to 2 m in the contiguous US, yet a null transform is often offered. NGS is replacing NAD 83 with NATRF2022, so check its adoption status before starting a long-lived US dataset.

## Verify

- Transform three published control points and compare with their official coordinates.
- Run the same test inside the production container, where grids are most often missing.
- Overlay the result on independent imagery at building scale; a constant offset means datum, a mirrored location means axes.

## References

- [PROJ: axis order FAQ](https://proj.org/en/stable/faq.html)
- [pyproj: advanced transformer usage](https://pyproj4.github.io/pyproj/stable/advanced_examples.html)
- [GDAL: OSR API tutorial, axis order](https://gdal.org/en/stable/tutorials/osr_api_tut.html)
- [NGS: new datums](https://geodesy.noaa.gov/datums/newdatums/index.shtml)
