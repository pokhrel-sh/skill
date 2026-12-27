---
name: tune-lidar-and-visual-slam
description: Tune lidar or visual SLAM so maps close loops correctly without folding, using slam_toolbox and trajectory metrics. Use when a map shows doubled walls, corridors come out too short, a loop closure snaps the map into the wrong place, tracking is lost on turns, or slam_toolbox falls behind the scan rate. Not for localising in a finished map; see localize-robots-in-known-maps.
license: MIT
metadata:
  subcategory: estimation
  technologies: ros2, slam_toolbox, lidar, visual-slam
  stage: optimize
  level: senior
  environment: linux
  tools: slam_toolbox, evo, rviz
  outputs: tuned SLAM configuration, map, trajectory error report
  related: localize-robots-in-known-maps, calibrate-robot-sensors, implement-visual-odometry, validate-robot-sensor-fusion
  version: '1.0'
  provenance: original
---

# Tune lidar and visual SLAM

End state: repeated runs over one route give maps that overlay each other, and each parameter change is justified by a metric on recorded data.

## Workflow

1. **Record once, tune offline.** One bag with odometry, scans, IMU and static transforms, including a loop driven in both directions. Tuning on a live robot changes the route and the parameters together.
2. **Grade the odometry first.** Accumulate scans in the `odom` frame over 5 m and one full rotation. If walls smear there, no back end will repair it: fix wheel calibration, extrinsics or timing.
3. **Deskew** any scan taken over a sweep. At 10 Hz and 1 rad/s, the start and end of one revolution differ by 5.7 degrees. For 3D lidar the per-point time field must exist and be in the unit the package expects.
4. **Tune the front end with loop closure disabled** (`do_loop_closing: false`). In slam_toolbox set `minimum_travel_distance` and `minimum_travel_heading` so consecutive scans overlap heavily, then `correlation_search_space_dimension` just larger than the odometry error between scans.
5. **Then enable loops, strict first.** Raise `loop_match_minimum_response_fine` and `loop_match_minimum_chain_size` until false closures vanish, then relax. A missed loop leaves drift; a false one destroys the map. A robust loss (`ceres_loss_function: HuberLoss`) limits the damage when wheels slip.
6. **Pick the mode by purpose.** Synchronous processing keeps every scan and may lag, which suits offline mapping. Asynchronous keeps up by skipping and wants `scan_queue_size: 1`.
7. **Save both products**: the serialised pose graph, needed to continue mapping or to localise with slam_toolbox, and the occupancy image. The image alone cannot be extended later.

## Visual SLAM specifics

| Symptom | First thing to change |
|---|---|
| Lost on fast turns | Shorter exposure and more light, before more features |
| Scale wrong or drifting | Monocular has none; add stereo, depth or IMU |
| Visual-inertial start fails | Excite all axes for several seconds; constant velocity makes scale unobservable |
| Good in the morning, bad at noon | Auto-exposure jumps and shadows; test relocalisation across times of day |
| Tracks people | Mask dynamic classes before feature selection |

## Pitfalls

- **Long smooth corridors are geometrically degenerate.** The matcher reports a confident answer while the direction along the corridor is unconstrained, so it comes out short. Look at the smallest eigenvalue of the registration Hessian, and let odometry decide that axis.
- **Rolling shutter with fast motion** acts like a calibration error that depends on speed.
- **A mirror, glass wall or dark floor** produces phantom rooms. Clip the range and mask the known surfaces.
- **`max_laser_range` rasterises the map; it is not the matching range.** Setting it larger than the sensor's reliable range draws noise into free space.
- **Old maps drawn from a serialised graph can flip or explode** if created before the March 2021 slam_toolbox frame fix; rebuild them from raw data.

## Verify

- Relative pose error per 10 m and absolute error after alignment, for each configuration on the same bags, in one table.
- Overlay maps from the forward and reverse runs; wall offset stays below two cells.
- Measure three long real distances with a tape or laser. Scale error is visible there when loops look perfect.
- Count accepted loop closures and inspect every one by eye on the final configuration.
- Processing time per scan stays below the scan period at the end of the longest run, not only at the start.

## References

- [slam_toolbox documentation](https://github.com/SteveMacenski/slam_toolbox)
- [KISS-ICP paper](https://arxiv.org/abs/2209.15397)
- [ORB-SLAM3 paper](https://arxiv.org/abs/2007.11898)
