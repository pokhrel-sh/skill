---
name: plan-mobile-robot-paths-with-nav2
description: Configure Nav2 planners, controllers, costmaps and behaviours for a specific robot base, and migrate parameters between ROS 2 distributions. Use when a robot hugs walls, oscillates near the goal, refuses narrow doors, ignores cmd_vel after an upgrade, or MPPI crawls below its speed limit. Not for people and moving vehicles; see avoid-dynamic-obstacles.
license: MIT
metadata:
  subcategory: planning
  technologies: ros2, nav2, python
  stage: implement
  level: mid
  environment: linux
  tools: nav2, rviz, ros2 cli
  outputs: nav2 parameter file, navigation acceptance results
  related: avoid-dynamic-obstacles, localize-robots-in-known-maps, implement-grid-and-navmesh-pathfinding, generate-smooth-trajectories
  version: '1.0'
  provenance: original
---

# Plan mobile robot paths with Nav2

End state: the robot reaches test goals at its intended speed with clearance you chose, and the parameter file matches the installed distribution.

## Decisions

| Base | Global planner | Controller |
|---|---|---|
| Round, differential or omni | NavFn, Smac 2D or Theta* | MPPI or DWB |
| Rectangular, differential or omni | Smac State Lattice | MPPI |
| Ackermann | Smac Hybrid-A* | MPPI with the Ackermann model, or Regulated Pure Pursuit |
| Must follow a drawn path exactly | Route server or fixed path | Regulated Pure Pursuit |

NavFn, Theta* and Smac 2D treat the robot as a point with a radius. A long robot therefore gets paths it cannot turn on, and shows up as "stuck in doorways".

## Workflow

1. **Enter the true shape.** Set `footprint` for non-circular bases, and `robot_radius` only for round ones. `footprint_padding` adds 0.01 m by default.
2. **Shape the cost field.** Make `inflation_radius` reach the middle of your corridors with a gentle `cost_scaling_factor`. A thin ring around walls leaves free space at zero cost, so the shortest path touches the ring.
3. **Size the local costmap for the horizon.** Its half-width must be at least `vx_max * time_steps * model_dt`. The stock values, 56 steps of 0.05 s, look 2.8 s ahead: at 0.5 m/s that is 1.4 m and fits a 3 m map; at 1.5 m/s it needs 8.4 m. When too small, MPPI slows down with no message.
4. **Match `model_dt` to the control period**, or smaller, never larger. Turn off `visualize` in production, since it costs a large share of the cycle.
5. **Wire the safety chain**: controller, velocity smoother, collision monitor, base. The collision monitor reads sensors directly, so it still acts when the costmap lags. It is not a certified safety function.
6. **First drives**: test the physical emergency stop with Nav2 active, cap `vx_max` at 0.2 m/s, clear the area, then widen step by step.

## Upgrading parameters

- **Humble or Jazzy to Kilted and later**: `cmd_vel` is `TwistStamped`. A base that expects `Twist` ignores it silently. Set `enable_stamped_cmd_vel` consistently on every node, or update the base.
- **To Lyrical**: path pruning moved from controllers into the controller server's `PathHandler`, so `prune_distance` and `transform_tolerance` under MPPI, DWB or RPP no longer apply. MPPI needs a motion model plugin entry (`diff_drive: {plugin: "mppi::DiffDriveMotionModel"}`), and the Rotation Shim nests its `primary_controller` parameters.
- Start from the `nav2_params.yaml` shipped with your distribution and re-apply your changes; do not carry the old file forward.

## Pitfalls

- **Goal oscillation** is often a goal checker tolerance below what localisation can hold. Tolerances of 0.25 m and 0.25 rad are defaults for a reason.
- **"Failed to make progress"** fires after 10 s without 0.5 m of movement. Slow, precise manoeuvres need their own progress checker settings.
- **A map with unknown cells and `allow_unknown: true`** plans through walls that nobody scanned.
- **Clearing costmaps as the first recovery** makes the robot forget an obstacle it cannot currently see and drive into it.
- **CPU starvation looks like bad tuning.** Look for missed control loop rate warnings before touching critics.

## Verify

- Run 50 goals covering doors, dead ends and reversals; log success, time, minimum clearance from raw scans and recovery count.
- `ros2 topic hz /cmd_vel` holds the configured rate during the hardest segment.
- `ros2 param dump /controller_server` contains no name absent from the distribution's configuration guide.
- Kill the controller server while moving slowly in a cleared area: the base stops by its own command timeout.

## References

- [Nav2 tuning guide](https://docs.nav2.org/rolling/configuration_and_development/tuning_guide/)
- [Kilted to Lyrical migration](https://docs.nav2.org/rolling/configuration_and_development/migration_guides/kilted/Kilted/)
- [MPPI controller configuration](https://docs.nav2.org/rolling/configuration_and_development/configuration_guide/controller_plugins/mppi_controller/configuring_mppic/)
