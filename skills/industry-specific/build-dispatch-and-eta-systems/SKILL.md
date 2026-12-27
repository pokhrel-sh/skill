---
name: build-dispatch-and-eta-systems
description: Assign on-demand jobs to drivers or couriers and predict arrival times that customers can trust, using live locations, batched matching and quantile estimates. Use when the nearest driver is across a river, ETAs are always optimistic, two drivers accept one job, or assignments flip-flop. Not for planning fixed multi-stop routes in advance; see solve-vehicle-routing-problems.
license: MIT
metadata:
  subcategory: logistics
  technologies: osrm, h3, redis, python
  stage: design
  level: senior
  environment: logistics backend
  tools: osrm, replay simulator
  outputs: matching loop, offer state machine, eta model, replay evaluation
  related: solve-vehicle-routing-problems, build-routing-with-osrm-or-valhalla, match-gps-traces-to-roads, index-locations-with-h3-or-s2, model-state-machines-explicitly
  version: '1.0'
  provenance: original
---

# Build dispatch and ETA systems

End state: each job has at most one accepted driver, assignment minimises lateness rather than distance, and the promised time holds at a stated rate.

## Workflow

1. **Clean the location stream.** Drop fixes with poor accuracy, keep device time and server time, and compute staleness. A driver with no update for 60 seconds is a candidate with unknown position, not one standing still.
2. **Shortlist by cells, rank by road time.** Take available drivers from surrounding H3 cells, then call a routing `table` service for travel times. Straight-line ranking fails at rivers, motorways and one-way systems.
3. **Match in short windows.** Collect jobs and drivers for a few seconds and solve an assignment problem, instead of greedy first-come matching. Tune the window by replay: longer improves pairing but delays every job.
4. **Define cost as expected lateness plus driver time**, including the job the driver is finishing. A driver five minutes from completing a drop next door may beat an idle one 10 minutes away.
5. **Guard acceptance** with a state machine and a conditional update: `offered` to `accepted` only if the job is still unassigned and the offer is unexpired. One open offer per driver.
6. **Predict ETA as a sum of stages:** preparation, travel to pickup, wait at pickup, travel to drop-off, parking and handover. Errors live mainly in the parts that are not driving.
7. **Publish a quantile.** Promise the 80th or 90th percentile and show a range. The mean of a right-skewed distribution is late much more often than people expect.

## Decisions

- **When to reassign:** only if the improvement exceeds a threshold (say, three minutes) and pickup has not begun. Without hysteresis, GPS noise makes assignments oscillate.
- **Stacking two jobs on one driver:** permit it when the first customer's extra delay stays under a limit you would tell them about.
- **Router estimate or learned model:** begin with router time multiplied by a factor per zone and hour. Train a model on the residual once you have several thousand completed trips per market.

## Pitfalls

- **Survivorship in training data.** Cancelled jobs were often the slowest. Train on completed trips only, and the model becomes optimistic. Include them as censored observations.
- Router free-flow speeds ignore traffic. OSRM's default profiles do not know that it is Friday at 17:30.
- "Arrived" taps are pressed early to please the system. Derive arrival from a geofence and dwell time.
- Refreshing the displayed ETA with each GPS fix causes jitter. Update when the change exceeds a minute or two, and never silently move a promise.
- Optimising each job alone empties an area. Penalise pulling the last driver from a zone with predicted demand.
- Rules that affect pay or access to work may count as algorithmic management, regulated for example by the EU Platform Work Directive (2024/2831). Keep decision logs, and ask counsel about notice and human review.

## Verify

- Replay a past week with real timestamps, under old and new policies; compare mean pickup time, 95th percentile lateness, distance and driver idle time.
- Calibration: of trips promised at the 90th percentile, about 90% arrive in time, per hour of day and per zone.
- Bias by remaining time: an ETA that is fair at 20 minutes out and optimistic at 5 minutes points to handover.
- Have 50 clients accept the same offer at once; exactly one succeeds.

## References

- [OSRM HTTP API, table service](https://project-osrm.org/docs/v5.24.0/api/)
- [H3 grid traversal functions](https://h3geo.org/docs/api/traversal/)
- [scikit-learn pinball loss for quantile models](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.mean_pinball_loss.html)
