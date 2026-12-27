---
name: avoid-dynamic-obstacles
description: Make a mobile robot react safely to people, forklifts and other robots by combining tracking, prediction, costmap hygiene, local planning and speed limits. Use when a robot freezes in crowds, swerves late, leaves ghost obstacles behind moving people, or stops too close. Not for static map planning; see plan-mobile-robot-paths-with-nav2.
license: MIT
metadata:
  subcategory: planning
  technologies: ros2, nav2, lidar
  stage: design
  level: senior
  environment: linux
  tools: nav2, rviz, ros2 bag
  outputs: speed envelope, avoidance configuration, encounter test suite
  related: plan-mobile-robot-paths-with-nav2, design-robot-safety-monitoring, track-multiple-objects, implement-steering-and-crowds
  version: '1.0'
  provenance: original
---

# Avoid dynamic obstacles

End state: speed is always low enough to stop within the space the sensors confirm as free, and avoidance only makes the motion more pleasant on top of that.

## Workflow

1. **Compute the speed envelope first.** With reaction time `t_r` from photon to brake, deceleration `a` under full load, sensing range `d` and margin `m`:

   ```text
   d >= v * t_r + v^2 / (2 * a) + v_person * (t_r + v / a) + m
   ```

   A robot at 1.5 m/s with 0.5 s latency and 1.0 m/s2 braking needs 1.9 m for itself, and a person walking at 1.6 m/s towards it covers 3.2 m meanwhile. Measure `t_r` and `a`; do not take them from the datasheet.
2. **Clean the costmap.** Trails come from marking without clearing. Check that `raytrace_max_range` exceeds `obstacle_max_range`, and that beams returning no hit still clear: many lidars report `inf`, and the obstacle layer discards those unless `inf_is_valid: true` is set for that source.
3. **Add prediction only where it helps.** Track centroids with a constant-velocity filter, project 1 to 2 s ahead with growing uncertainty, and mark that as cost, not as lethal. Beyond 2 s, walking direction is a guess.
4. **Choose the local method by who cooperates.**

   | Others | Method |
   |---|---|
   | Your own fleet, sharing velocity | ORCA; both sides take half of the avoidance |
   | People | MPPI or DWB with predicted cost, passing behind the person |
   | Forklifts and vehicles | Yield, by map zones and speed limits |

5. **Put the last line outside the planner**: a collision monitor with a stop zone, a slowdown zone and velocity-dependent polygons, and below that the certified scanner fields.
6. **Trial order**: simulation, then a soft dummy on a rail, then trained staff. Before the dummy test, verify the stopping distance at each speed with an empty lane and a person holding the wireless stop.

## Pitfalls

- **ORCA assumes reciprocity.** A person who is not looking takes no share, so the robot avoids only half of the conflict. Use the full correction for agents that do not cooperate.
- **The freezing robot problem** follows from planning around every possible future. Lower the prediction uncertainty, or allow the robot to slow down and keep a direction, rather than demanding a path with zero risk.
- **Dodging left and right** arises when the plan flips each cycle. Add a cost for changing side, or hold the choice for about a second.
- **The scanner height misses people** who are bending, forklift tines and overhanging loads. A 2D lidar at 20 cm sees legs of a table and not its edge.
- **Occlusion is an obstacle.** At a blind corner, assume that someone steps out, and derive the speed from the visible distance.
- **Slowing smoothly for comfort** adds braking distance; the envelope must use the ramp that really applies.

## Verify

- Script the encounters: head-on, crossing from each side, overtaking, stepping out from a blind corner, standing still and then moving. Run each 20 times with varied timing.
- Report minimum separation, time to collision, stops per encounter and delay. Mean values hide the one near miss, so also list the worst case.
- Replay recorded crowds from bags and count ghost cells one second after a person leaves.
- Block the network and overload the CPU during a crossing in simulation; the robot stops instead of coasting on old commands.

## References

- [Collision monitor configuration](https://docs.nav2.org/rolling/configuration_and_development/configuration_guide/core_servers/collision_monitor/configuring_collision_monitor_node/)
- [Optimal reciprocal collision avoidance](https://gamma.cs.unc.edu/ORCA/)
- [Nav2 tuning guide](https://docs.nav2.org/rolling/configuration_and_development/tuning_guide/)
