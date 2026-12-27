---
name: compute-distances-and-areas-correctly
description: Measure lengths, areas, buffers and nearest neighbours in real metres with geodesic or equal-area methods. Use when distances come out in degrees, areas look too large in the north, ST_Distance returns 0.003, or a buffer turns into an ellipse on the map. Not for picking a storage CRS or fixing swapped axes; see choose-coordinate-reference-systems.
license: MIT
metadata:
  subcategory: foundations
  technologies: postgis, pyproj, shapely, geopandas
  stage: implement
  level: mid
  environment: any
  tools: psql, python
  outputs: measurement functions, error budget, reference-value tests
  related: choose-coordinate-reference-systems, optimize-postgis-spatial-queries, implement-geofencing-at-scale, repair-invalid-geometries
  version: '1.0'
  provenance: original
---

# Compute distances and areas correctly

End state: each measurement names its method and unit, and matches a reference value within a stated tolerance.

## Decisions

| Situation | Method |
|---|---|
| Lengths or areas anywhere on Earth | Geodesic on the ellipsoid: PostGIS `geography`, `pyproj.Geod` |
| Millions of short distances, 0.5% error is fine | Sphere: `ST_Distance(a, b, false)` or haversine |
| Many operations inside one small region | Project once to a local grid, then use planar functions |
| Area statistics across a continent or the globe | Equal-area projection, for example EPSG:6933 worldwide |
| Travel distance | A road network, not geometry; straight lines understate it |

## Workflow

1. Write the required tolerance down first. A delivery-radius check tolerates 0.5%; cadastral area does not.
2. Search the code for `.distance(`, `.area`, `.buffer(`, `ST_Length`, `ST_Area` and check the CRS of each input. Shapely has no CRS and always answers in coordinate units.
3. Replace degree arithmetic:

   ```python
   from pyproj import Geod

   geod = Geod(ellps="WGS84")

   def area_m2(polygon):
       return abs(geod.geometry_area_perimeter(polygon)[0])

   def distance_m(lon1, lat1, lon2, lat2):
       return geod.inv(lon1, lat1, lon2, lat2)[2]
   ```

4. In SQL, cast deliberately: `ST_Area(geom::geography)`, `ST_DWithin(a.geog, b.geog, 500)`. A cast inside a `WHERE` clause needs a matching index on `(geom::geography)`.
5. For metre buffers, project to a local CRS centred on the feature. `ST_Buffer(geography, m)` picks a planar CRS internally, so it degrades for features spanning several UTM zones.

## Pitfalls

- **Web Mercator metres are not metres.** Lengths are inflated by 1/cos(latitude) and areas by its square: at 60 degrees that is 2 times and 4 times. Results look right near the equator, so tests written there pass.
- **`geometry_area_perimeter` is signed.** Clockwise rings give negative areas. Summing mixed windings cancels silently, so take the absolute value per polygon.
- **A two-point edge means different things.** In `geometry` it is straight in the CRS; in `geography` it is a great circle. The 49th-parallel border stored as two vertices bulges north by tens of kilometres. Densify long edges with `ST_Segmentize` before casting.
- **`ST_DWithin` on `geometry(…,4326)` takes degrees.** Passing 500 matches the whole planet and appears as a slow query, not as a wrong one.
- **GPS track length grows with sampling rate.** Jitter around a stationary point adds distance; filter by speed and accuracy, or snap to roads, before summing.
- **Antimeridian features** measured in planar coordinates come out almost 360 degrees wide. Geodesic functions handle them; planar code needs `ST_ShiftLongitude` or a split.
- **`ST_Length` ignores Z.** Use `ST_3DLength` in a projected CRS whose vertical unit equals its horizontal unit.

## Verify

- Assert a known geodesic: Boston (-71.06, 42.36) to London (-0.13, 51.5) is about 5,279 km on WGS 84.
- Assert that a 1 by 1 degree cell with one corner at (0, 0) is about 12,309 km2, and compare with the same cell at 60 degrees north, which must be roughly half.
- Compute one real sample both geodesically and with the production method, and check the difference against the tolerance at the northernmost and southernmost data.

## References

- [PostGIS: geography type](https://postgis.net/docs/using_postgis_dbmanagement.html#PostGIS_Geography)
- [PostGIS: ST_DWithin](https://postgis.net/docs/ST_DWithin.html)
- [pyproj: Geod](https://pyproj4.github.io/pyproj/stable/api/geod.html)
