---
name: build-routing-with-osrm-or-valhalla
description: Run a self-hosted road routing service with OSRM or Valhalla, including data builds, profiles, matrices and safe updates. Use when hosted routing is too costly, when you see TooBig, NoRoute or null matrix cells, when routes cross closed roads, or decoded route shapes land in the wrong place. Not for ordering stops; see solve-vehicle-routing-problems.
license: MIT
metadata:
  subcategory: routing
  technologies: osrm, valhalla, openstreetmap, docker
  stage: implement
  level: mid
  environment: linux
  tools: docker, osmium, curl
  outputs: routing service, data build pipeline, golden-route tests
  related: match-gps-traces-to-roads, solve-vehicle-routing-problems, extract-data-from-openstreetmap, build-transit-routing-from-gtfs
  version: '1.0'
  provenance: original
---

# Build routing with OSRM or Valhalla

End state: the service answers from a dated map extract, unreachable pairs are handled explicitly, and a new extract goes live only after golden routes pass.

## Decisions

| Need | Choose |
|---|---|
| Very fast car matrices, one or two fixed vehicle profiles | OSRM; the profile is compiled into the data |
| Truck height, toll avoidance or bike type per request | Valhalla; costing is applied at query time |
| Isochrones, time-dependent restrictions, tiled low-memory data | Valhalla |
| Frequent traffic updates | OSRM with MLD: re-run `osrm-customize --segment-speed-file` only |
| Huge matrices with rarely changing speeds | OSRM with contraction hierarchies |

## Workflow

1. **Clip the map with a margin** around the service area. Best routes leave the administrative boundary, and a tight clip creates false detours.
2. **Build OSRM** with MLD, the recommended default:

   ```bash
   IMG=ghcr.io/project-osrm/osrm-backend
   docker run -t -v "$PWD:/data" $IMG osrm-extract -p /opt/car.lua /data/region.osm.pbf
   docker run -t -v "$PWD:/data" $IMG osrm-partition /data/region.osrm
   docker run -t -v "$PWD:/data" $IMG osrm-customize /data/region.osrm
   docker run -p 5000:5000 -v "$PWD:/data" $IMG osrm-routed --algorithm mld --max-table-size 1000 /data/region.osrm
   ```

   For **Valhalla**, build admin and time-zone databases before tiles. Without them, driving side, border penalties and local departure times are wrong, though the build succeeds.
3. **Check snapping on each response.** Every waypoint reports its snapped location; reject results when the distance from the input is large for your use.
4. **Handle nulls.** `/table` returns `null` for unreachable pairs. Converting that to 0 makes an island the cheapest stop.
5. **Update blue-green.** Build beside the live service, run golden routes, switch, keep the previous data one cycle.

## Pitfalls

- **Coordinate order differs.** OSRM paths are `lon,lat`; Valhalla JSON uses named `lat` and `lon`; encoded polylines hold latitude first in both.
- **Shapes ten times off.** OSRM's default `polyline` has precision 5, Valhalla's shape has precision 6. Decoding with the wrong one scales coordinates by 10.
- **`TooBig` is a server limit, not a data problem.** `osrm-routed` accepts 100 table locations and 100 matching points by default. Valhalla has `service_limits` per costing in its configuration.
- **OSRM `hint` values die with the dataset.** Clients that cache them across an update get odd snapping.
- **Algorithm and files must agree.** Data prepared with `osrm-contract` does not run under `--algorithm mld`.
- **Free-flow durations are optimistic in cities.** Calibrate with observed trips by hour before promising arrival times.
- **Extraction memory is much higher than serving memory**, so build on a different machine from the one that serves.
- **Matrices are asymmetric.** Do not halve the work by mirroring them where one-way streets exist.

## Verify

- Keep 30 golden pairs with expected duration ranges: a ferry, a motorway junction, a gated street, a one-way loop and an unreachable island.
- Compare a random sample with an independent router. Investigate ratios outside 0.8 to 1.25 instead of tuning averages.
- Assert that a known closed or truck-restricted road is absent from the returned geometry.
- Load test with the real matrix size at the 99th percentile, not with single routes.
- Show OpenStreetMap attribution wherever routes are displayed.

## References

- [OSRM HTTP API](https://github.com/Project-OSRM/osrm-backend/blob/master/docs/http.md)
- [OSRM: README, algorithms and Docker](https://github.com/Project-OSRM/osrm-backend#readme)
- [Valhalla: routing API](https://valhalla.github.io/valhalla/api/turn-by-turn/api-reference/)
