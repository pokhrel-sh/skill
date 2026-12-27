---
name: generate-smooth-trajectories
description: Turn waypoints into time-parameterised trajectories within velocity, acceleration and jerk limits, using TOPP-style methods, Ruckig or splines, and feed them to controllers correctly. Use when a robot vibrates or trips on overcurrent at waypoints, when a spline overshoots into an obstacle, or when joint_trajectory_controller moves in jerks or rejects the goal.
license: MIT
metadata:
  subcategory: planning
  technologies: ruckig, ros2, python, c++
  stage: implement
  level: mid
  environment: any
  tools: ruckig, numpy, moveit
  outputs: trajectory generator, limit and continuity tests
  related: plan-motions-with-moveit, tune-pid-controllers, implement-sampling-based-planners, plan-mobile-robot-paths-with-nav2
  version: '1.0'
  provenance: original
---

# Generate smooth trajectories

End state: a timed trajectory that respects every limit at the controller's sampling rate, starts from the actual state and ends at rest.

## Decisions

| Situation | Tool |
|---|---|
| Geometric path given, fastest timing wanted | Time-optimal path parameterisation. In MoveIt, `AddTimeOptimalParameterization` |
| Target changes while moving | Ruckig, state to state, inside the control loop |
| Fixed timing between two states | Quintic polynomial per joint |
| Many waypoints that must be hit | C2 cubic spline, with limits checked afterwards |
| Corners where passing near is enough | Straight segments with parabolic blends of stated radius |

The community version of Ruckig sends intermediate waypoints to a cloud service for calculation. It is not real-time in that mode, and your path leaves the machine. State-to-state use is fully local.

## Workflow

1. **Separate path from timing.** Fix the geometry and its collision check first, then time it. Any later step that changes geometry needs a new collision check.
2. **Start from the commanded state when replanning in motion**, including velocity and acceleration. Starting from the measured position adds the tracking error as a step.
3. **Set limits below the hardware's.** Leave 10 to 20 percent for the feedback controller to correct with. Acceleration limits from the datasheet assume no payload.
4. **Rescale uniformly if a limit is exceeded.** Stretching time by `k` divides velocity by `k`, acceleration by `k ** 2` and jerk by `k ** 3`, so:

   ```python
   def stretch(v_peak, a_peak, j_peak, v_max, a_max, j_max):
       return max(1.0, v_peak / v_max,
                  (a_peak / a_max) ** 0.5,
                  (j_peak / j_max) ** (1.0 / 3.0))
   ```

5. **Send the derivatives.** `joint_trajectory_controller` picks its interpolation from the fields supplied:

   | Fields in each point | Interpolation | Continuous in |
   |---|---|---|
   | positions | linear | position only |
   | positions, velocities | cubic | velocity |
   | positions, velocities, accelerations | quintic | acceleration |

   Position-only points give a velocity step at each waypoint. That step is the shaking.
6. **End with zero velocity**; otherwise the goal is rejected unless `allow_nonzero_velocity_at_trajectory_end` is set.
7. **First run on hardware** at 10 percent speed scaling, with the brake and stop chain checked and nobody inside the reach envelope.

## Pitfalls

- **Splines overshoot between waypoints.** A C2 spline through closely spaced points followed by a long gap can swing outside the hull of the points and hit something. Sample densely and re-check collisions.
- **Checking limits at waypoints misses the peaks**, which fall in between. Check at the controller rate.
- **Time-optimal profiles are bang-bang in acceleration**, so they excite structural modes. Add a jerk limit, or notch the first resonance.
- **A jerk limit made very low can lengthen the stopping distance** beyond the clearance. Emergency deceleration should bypass the smoother.
- **Rounding `time_from_start` to milliseconds** at 1 kHz sampling creates visible velocity ripple.
- **On Lyrical, `constraints.goal_time` defaults to 10 s, and 0.0 no longer means "wait forever"**; use a negative value for that.
- **Yaw needs unwrapping before fitting.** Interpolating from 179 to -179 degrees spins the robot around.

## Verify

- Sample at the controller period and assert `max(abs(v))`, `max(abs(a))` and `max(abs(j))` against limits, by finite differences instead of the generator's own derivatives.
- Position and velocity steps between consecutive samples never exceed limit times period, including at the splice of a replanned segment.
- Record motor current for the old and the new trajectory at equal duration; peaks at waypoints drop.
- Fuzz with 10,000 random start and end states, including starts that are already moving towards a limit.

## References

- [Joint trajectory controller](https://control.ros.org/rolling/doc/ros2_controllers/joint_trajectory_controller/doc/userdoc.html)
- [Ruckig](https://github.com/pantor/ruckig)
- [Jerk-limited real-time trajectory generation](https://arxiv.org/abs/2105.04830)
