---
name: implement-geofencing-at-scale
description: Detect enter, exit and dwell events for many moving devices against many zones without flapping, missed crossings or duplicate alerts. Use when geofence alerts fire repeatedly at a boundary, fast vehicles skip small zones, phones hit the region limit, or point-in-polygon checks cannot keep up with the event rate.
license: MIT
metadata:
  subcategory: analysis
  technologies: postgis, redis, h3, kafka
  stage: design
  level: senior
  environment: backend service, mobile
  tools: any
  outputs: event semantics, matching service, state model, replay tests
  related: index-locations-with-h3-or-s2, optimize-postgis-spatial-queries, track-location-with-low-battery-use, build-idempotent-message-consumers, match-gps-traces-to-roads
  version: '1.0'
  provenance: original
---

# Implement geofencing at scale

End state: each real crossing gives exactly one business event, late and noisy positions do not change history silently, and the cost per position is independent of the total number of zones.

## Decisions

| Where to evaluate | When |
|---|---|
| On the phone with OS geofences | Few zones, battery matters, minutes of delay are fine |
| Phone holds the nearest zones, server refreshes the set | Many zones per user. iOS allows 20 monitored regions per app, Android 100 |
| Server stream processor | Vehicles that already report, large zones sets, audit needs |

## Workflow

1. **Define the event contract**: which accuracy counts, how long inside means "entered", what happens after a gap in signal. Write it as a table of examples.
2. **Index zones in memory** on each worker: an R-tree of prepared polygons, or a hash from cell to zones with a flag for cells entirely inside. Only border cells need an exact test.
3. **Keep state per device and zone**: `outside`, `candidate-in`, `inside`, `candidate-out`, plus time and sequence of the last processed position.
4. **Use two boundaries.** Enter on the true polygon, exit only beyond a buffer larger than typical error, for example 30 to 50 m, or after N consecutive outside points.
5. **Test the path, not only the point.** Intersect the segment between consecutive positions with small zones. At 100 km/h and 30 s intervals a vehicle moves over 800 m between points.
6. **Partition the stream by device id**, so that one worker sees each device in order, and emit with a deterministic id such as device, zone, transition and entry time.

## Pitfalls

- **Ignoring reported accuracy.** A position with 300 m accuracy inside a 100 m zone is no evidence. Discard it or treat it as "unknown", never as an exit.
- **Late data after a tunnel.** Phones upload buffered positions in one burst. Evaluate by event time and let a watermark decide when a transition is final.
- **Zone edits create false crossings.** A device that has not moved becomes "inside". Version zones and mark such transitions as configuration changes.
- **No position is not an exit.** Loss of signal needs its own timeout event, or parked vehicles with sleeping trackers leave constantly.
- **Bounding-box shortcuts** approve L-shaped sites wrongly at the inner corner; always finish with the exact polygon.
- **Circles on phones, polygons on the server** disagree at the edge. Treat the phone event as a wake-up and confirm on the server.
- **Android geofences are lost** after reboot, or when location services were disabled. Register them again on boot; iOS regions persist but require "always" permission.
- **Hot zones** such as a depot make one key heavy if state is partitioned by zone.

## Verify

- Replay recorded tracks with labelled crossings and score missed, false and duplicated events separately.
- Synthetic tests: a random walk with 15 m noise exactly on the border for an hour must produce at most one enter. A straight pass at high speed across a 50 m zone must produce an enter and an exit.
- Shuffle and duplicate the input stream; final events must be the same.
- Load test at peak position rate with ten times the current zone count, and confirm that latency barely moves.
- Watch enters minus exits per zone over a day. Growth without limit means lost exits.

## References

- [Apple: monitoring geographic regions](https://developer.apple.com/documentation/corelocation/monitoring-the-user-s-proximity-to-geographic-regions)
- [Android: create and monitor geofences](https://developer.android.com/develop/sensors-and-location/location/geofencing)
- [PostGIS: ST_Intersects](https://postgis.net/docs/ST_Intersects.html)
