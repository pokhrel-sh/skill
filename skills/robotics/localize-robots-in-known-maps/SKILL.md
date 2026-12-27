---
name: localize-robots-in-known-maps
description: Localise a mobile robot in an existing map with AMCL, scan matching or GNSS, including initial pose, recovery from kidnapping and health monitoring. Use when AMCL never converges, the pose drifts while parked, the robot is confident but in the wrong aisle, or localisation dies after the warehouse is rearranged. Not for building the map; see tune-lidar-and-visual-slam.
license: MIT
metadata:
  subcategory: estimation
  technologies: ros2, nav2, amcl, slam_toolbox
  stage: operate
  level: mid
  environment: linux
  tools: nav2_amcl, rviz, ros2 cli
  outputs: localiser configuration, health monitor, recovery procedure
  related: tune-lidar-and-visual-slam, plan-mobile-robot-paths-with-nav2, implement-extended-kalman-filters, manage-robot-transforms-with-tf2
  version: '1.0'
  provenance: original
---

# Localize robots in known maps

End state: the robot knows where it is, knows when it does not, and stops navigating in the second case.

## Decisions

| Environment | Localiser |
|---|---|
| Indoor, 2D lidar, stable walls | AMCL |
| Indoor, and the map changes weekly | slam_toolbox in localisation mode, with its serialised pose graph and rolling scan buffer |
| Repeating aisles or large open halls | Either one, plus markers or reflectors to break the symmetry |
| Outdoor with open sky | RTK GNSS fused with odometry, lidar near buildings |
| 3D lidar, ramps, several floors | Scan-to-map registration in 3D, with an external floor decision |

## Workflow

These steps are for AMCL.

1. **Check the map before the filter.** Overlay a live scan at a surveyed pose. If walls are offset at the far end, the map is distorted and no tuning will hold.
2. **Give a starting pose automatically**: `set_initial_pose: true` with `initial_pose.x`, `.y` and `.yaw` for a dock, or a marker seen at boot. Global search over a whole building needs a clear area and motion, and often picks the wrong aisle.
3. **Set motion noise from data.** `alpha1` to `alpha5` describe odometry noise. Drive 10 m and ten rotations, compare with truth, and raise the values until the particle cloud covers the error. They are too small when the cloud is a dot that lags.
4. **Turn on recovery if kidnapping is possible.** `recovery_alpha_slow` and `recovery_alpha_fast` default to 0.0, so random particles are never injected and a wrong belief is final. Start at 0.001 and 0.1.
5. **Raise `max_beams`** from 60 where the scene is ambiguous and CPU allows, and enable `do_beamskip` with the `likelihood_field_prob` model in crowds.
6. **Re-localise on demand**: call `/reinitialize_global_localization` to spread particles, then move under supervision; `/request_nomotion_update` forces filter updates while standing.

Before any motion with an unknown pose, limit speed to walking pace or less, keep the lidar-based protective stop active, and have a person in view of the robot.

## Pitfalls

- **Covariance is not a health signal.** A cloud converged in the wrong aisle is tight. Score the scan against the map instead: the share of beams ending within 10 cm of an occupied cell.
- **A parked robot gets no corrections.** Updates need `update_min_d` of 0.25 m or `update_min_a` of 0.2 rad, so a person pushing it slowly may go unnoticed.
- **`transform_tolerance: 1.0` dates the published transform one second ahead**, so a dead AMCL keeps looking alive for that long.
- **An initial pose stamped in any frame other than the global one is ignored**, with only a warning. RViz sends it in its Fixed Frame, so a view left on `odom` makes the button look broken.
- **Editing the map image in a paint tool** can turn grey unknown cells into free ones, depending on `free_thresh` and `occupied_thresh`. Reload it and inspect.
- **Movable pallets in the map** pull the pose. Remove everything that is not a wall, column or fixed rack before release.

## Verify

- Start at 20 poses spread over the site, including the worst aisles; record converged-correct, converged-wrong and not-converged. The middle number must be zero, or be detected by the monitor.
- Kidnap test in a fenced area: lift the robot 5 m away; it either recovers or declares itself lost within the stated time.
- Repeatability at a surveyed mark, approached from four directions, stays within the docking tolerance.
- Cover the lidar with the drive disabled. The health score falls and navigation is cancelled.

## References

- [AMCL parameters](https://docs.nav2.org/rolling/configuration_and_development/configuration_guide/others/configuring_amcl/)
- [slam_toolbox localisation mode](https://github.com/SteveMacenski/slam_toolbox)
- [Mapping and localisation setup in Nav2](https://docs.nav2.org/rolling/configuration_and_development/first_time_robot_setup_guide/sensors/mapping_localization/)
