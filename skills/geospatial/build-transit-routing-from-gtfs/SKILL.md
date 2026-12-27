---
name: build-transit-routing-from-gtfs
description: Build public-transport trip planning from GTFS and GTFS Realtime using MOTIS, OpenTripPlanner or your own RAPTOR. Use when after-midnight trips are a day off, journeys vanish after a feed update, transfers look impossible, realtime delays never match, or a planner returns no transit results.
license: MIT
metadata:
  subcategory: routing
  technologies: gtfs, gtfs-realtime, opentripplanner, motis
  stage: implement
  level: senior
  environment: backend service
  tools: gtfs-validator, motis, opentripplanner
  outputs: validated feeds, routing service, journey regression set
  related: build-routing-with-osrm-or-valhalla, extract-data-from-openstreetmap, solve-vehicle-routing-problems
  version: '1.0'
  provenance: original
---

# Build transit routing from GTFS

End state: planned journeys match the agency's published timetable, including nights, holidays and clock changes, and an expired feed raises an alarm before riders notice.

## Decisions

| Need | Start with |
|---|---|
| Regional or national planner, small memory, geocoding and tiles included | MOTIS |
| Rich city planner: fares, bike share, accessibility detail, GraphQL API | OpenTripPlanner 2 |
| Reachability analysis over many departure times | R5 through `r5py` or `r5r` |
| Embedded in your product with unusual rules | Your own RAPTOR; the data model below still applies |

## Workflow

1. **Validate every feed version**: `java -jar gtfs-validator-cli.jar -i feed.zip -o report/`. Block on errors, review new warning types.
2. **Check coverage dates.** Compute active services per day for the next 30 days from `calendar.txt` and `calendar_dates.txt`. A sudden drop means an expiring or half-published feed. Some feeds use only `calendar_dates.txt`.
3. **Build with streets.** Crop OpenStreetMap to the stops' bounding box plus walking distance, with complete ways, or station access breaks at the edge.
4. **Run the engine.** MOTIS: `motis config my.osm.pbf gtfs.zip`, `motis import`, `motis server`. OpenTripPlanner: `java -Xmx8G -jar otp-shaded-VERSION.jar --build --save DIR`, then start with `--load DIR`; release 2.10 needs Java 25.
5. **Add realtime last**, after static journeys pass. Match on `trip_id` together with `start_date`.
6. **Return alternatives, not one winner**: earliest arrival, fewest transfers, least walking. RAPTOR's rounds give the transfer trade-off directly.

## Pitfalls

- **Times exceed 24:00:00.** `25:10:00` belongs to the previous service day. Storing it in a time column fails or wraps.
- **GTFS time zero is noon minus 12 hours, not midnight.** The two differ on the days clocks change, which produces one-hour errors twice a year.
- **Between two midnights, two service days run.** Search yesterday's services as well as today's.
- **Untimed stops have empty times.** Interpolate them; reading empty as 0 creates trips that teleport.
- **Repeated `block_id`** means the vehicle continues, so riders can stay seated. Ignoring it invents a transfer.
- **`frequencies.txt` with `exact_times=0`** is a headway, not a schedule. Do not present an exact departure time.
- **RAPTOR needs transitively closed footpaths**: if A links to B and B to C, A to C must exist. Otherwise some valid transfers are never found, with no error.
- **Ids are unique only inside one feed.** Prefix with a feed id before merging agencies.
- **Realtime that "does nothing"** is usually a static feed one version behind the producer's trip ids. Report the share of matched trip updates as a metric.

## Verify

- Keep about 50 journeys checked against the agency's own planner: last train, holiday, a trip after midnight, the clock-change night, a wheelchair route.
- Compute the departures at three stops for one day and compare them with the printed timetable.
- Replay a recorded realtime feed containing a cancellation and an added trip, and confirm that both alter results.
- Alert when service coverage falls under 14 days ahead or matched trip updates fall below the usual level.

## References

- [GTFS Schedule reference](https://gtfs.org/documentation/schedule/reference/)
- [GTFS Realtime reference](https://gtfs.org/documentation/realtime/reference/)
- [OpenTripPlanner: configuration](https://docs.opentripplanner.org/en/latest/Configuration/)
- [MOTIS](https://github.com/motis-project/motis#readme)
