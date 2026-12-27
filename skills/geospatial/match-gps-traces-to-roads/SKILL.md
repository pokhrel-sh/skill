---
name: match-gps-traces-to-roads
description: Snap noisy GPS traces to the road network with a hidden Markov map matcher in OSRM or Valhalla, and judge match quality. Use when tracks zigzag between parallel roads, NoMatch is returned, matched distance is far from odometer distance, or a trace splits into fragments. Not for smoothing sensor data on the device; see process-motion-sensor-data.
license: MIT
metadata:
  subcategory: routing
  technologies: osrm, valhalla, gps, openstreetmap
  stage: implement
  level: mid
  environment: backend service
  tools: osrm-routed, valhalla, curl
  outputs: matching pipeline, per-trip quality flags, labelled test set
  related: build-routing-with-osrm-or-valhalla, track-location-with-low-battery-use, process-motion-sensor-data, implement-extended-kalman-filters
  version: '1.0'
  provenance: original
---

# Match GPS traces to roads

End state: each trip has matched edges, a distance, and a quality flag, so poor matches are visible instead of silently billed.

## Workflow

1. **Clean before matching.** Drop duplicates and out-of-order timestamps, points with reported accuracy worse than about 50 m, and jumps implying impossible speed. Collapse stationary clusters into one point, since jitter while parked is the main source of loops.
2. **Resample to a sensible interval.** Points 1 to 10 s apart work well. Beyond about 60 s several routes fit equally, and the matcher is guessing.
3. **Send accuracy and time.** The emission probability comes from the accuracy, the transition probability from the difference between route and straight-line distance.

   ```bash
   curl "http://localhost:5000/match/v1/driving/$COORDS?timestamps=$TS&radiuses=$RADII&gaps=split&tidy=true&overview=full&geometries=geojson&annotations=nodes"
   ```

   In Valhalla use `trace_attributes` with `"shape_match": "map_snap"` and `trace_options.gps_accuracy` to get edge ids and speeds; `trace_route` returns directions.
4. **Split long trips** into windows below the server limit (OSRM's default is 100 points), overlapping by 10 to 20 points, and join them at an unambiguous point. OSRM marks these with `alternatives_count` equal to 0.
5. **Classify the result.** Accept, review or reject from confidence, the share of unmatched points and the ratio of matched to raw distance.

## Decisions

| Symptom | Adjust |
|---|---|
| `NoMatch`, or many null tracepoints | Larger radius; OSRM's default is 5 m, tight for phones |
| Jumps between parallel carriageways | Smaller radius, denser sampling, true accuracy values |
| Trip cut into pieces at tunnels | OSRM `gaps=ignore`; Valhalla `breakage_distance`, 2,000 m by default |
| Zigzag into side streets for pedestrians | Raise `turn_penalty_factor` in Valhalla |
| Path is from a prior Valhalla route | `edge_walk`, which demands a nearly exact shape |

## Pitfalls

- **A bigger radius is not safer.** It is a standard deviation in OSRM, so candidates multiply and distant roads become plausible. Valhalla caps `search_radius` at 100 m.
- **A null tracepoint is an outlier that was removed**, not an error. Code that zips tracepoints with inputs must keep the nulls.
- **One request may return several `matchings`.** Reading only the first loses the remainder of the trip.
- **Phones already filter positions.** Fused providers and navigation apps may snap to roads themselves, so apparently perfect input can sit confidently on the wrong road.
- **Map errors look like GPS errors.** Repeated failure at one place across many vehicles means a missing or misclassified road. Aggregate failures by location.
- **Car parks, yards and ferries** are outside the drivable network. Forced matching there adds phantom distance; keep the raw path for such parts.
- **Traces are personal data.** Home and work are obvious from endpoints even without a name. Trim or coarsen ends before sharing test sets.

## Verify

- Hand-label 30 trips including a motorway beside a frontage road, a tunnel, a dense centre and a roundabout; score by length of correctly matched edges.
- Compare matched distance with odometer distance per trip and inspect both tails.
- Subsample good traces to 30 and 60 s and measure how accuracy falls. This sets the minimum sampling interval you can support.
- Plot raw and matched lines together for the ten lowest-confidence trips after each configuration change.

## References

- [OSRM: match service](https://github.com/Project-OSRM/osrm-backend/blob/master/docs/http.md#match-service)
- [Valhalla: map matching API](https://github.com/valhalla/valhalla/blob/master/docs/docs/api/map-matching.md)
- [Valhalla Meili: matching algorithms](https://github.com/valhalla/valhalla/blob/master/docs/docs/contributing/architecture/meili/algorithms.md)
