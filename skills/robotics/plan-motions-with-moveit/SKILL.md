---
name: plan-motions-with-moveit
description: 'Configure and operate MoveIt 2 for manipulator planning, from SRDF and joint limits to pipelines, planning scene and execution. Use on "No acceleration limit was defined for joint", "Invalid Trajectory: start point deviates from current robot state", plans that clip thin obstacles, very slow arm motion, or configs from Humble that fail to load on Jazzy or Lyrical.'
license: MIT
metadata:
  subcategory: planning
  technologies: moveit, ros2, ompl, pilz
  stage: implement
  level: mid
  environment: linux
  tools: moveit setup assistant, rviz, ros2 cli
  outputs: moveit_config package, planning scene, execution test
  related: solve-inverse-kinematics, implement-sampling-based-planners, generate-smooth-trajectories, describe-robots-with-urdf
  version: '1.0'
  provenance: original
---

# Plan motions with MoveIt

End state: every executed motion was planned against a current scene, timed within real joint limits, and stopped when the arm did not follow it.

## Workflow

1. **Generate the config** with the Setup Assistant, then own the files. Sample the self-collision matrix densely, and review every pair marked "Never": a pair that merely was not sampled in collision is not proof.
2. **Complete `joint_limits.yaml`.** URDF has no acceleration limits before version 1.2, and time parameterisation fails without them:

   ```yaml
   joint_limits:
     joint_1:
       has_velocity_limits: true
       max_velocity: 2.0
       has_acceleration_limits: true
       max_acceleration: 4.0
   default_velocity_scaling_factor: 0.1
   default_acceleration_scaling_factor: 0.1
   ```

   The 0.1 defaults explain an arm that crawls. Raise the factor per request, not globally.
3. **Update old pipeline files.** From Jazzy, `planning_plugin` became the list `planning_plugins`, and adapters split into `request_adapters` and `response_adapters`, with namespaces `default_planning_request_adapters/` and `default_planning_response_adapters/`. Order matters: `AddTimeOptimalParameterization`, then `AddRuckigTrajectorySmoothing` if you need jerk limits, then `ValidateSolution`.
4. **Pick a planner by motion type.**

   | Motion | Planner |
   |---|---|
   | Free space to a goal | OMPL RRTConnect |
   | Exact line, circle or repeatable point to point | Pilz `LIN`, `CIRC`, `PTP` |
   | Smooth cost-driven path near obstacles | CHOMP or STOMP, seeded from OMPL |
   | Joystick or visual servoing | MoveIt Servo |

5. **Maintain the scene.** Add the table and fixtures before the first plan, attach grasped objects with their touch links, and clear the depth octomap when it goes stale.
6. **Execute behind gates.** Confirm that the emergency and protective stops work with the planner running, set the controller's speed override to 10 percent, view the ghost trajectory, then allow execution. Increase speed after three clean cycles.

## Reading failures

- **Start point deviates**: the arm moved after planning, or feedback lags. `allowed_start_tolerance` is 0.01 rad by default. Replan from the current state; widening the tolerance makes the controller jump at the start.
- **Controller is taking too long**: execution is cut off at 1.1 times the planned duration plus 0.5 s. Active speed scaling on the pendant triggers this. Disable duration monitoring only if the driver supervises progress.
- **Unable to sample any valid states for goal tree**: IK or collision at the goal. Check the goal with collisions ignored to see which.
- **Works at first, fails after a grasp**: the object touches the table in the model. Add the support surface to the allowed collisions only for the lift.

## Pitfalls

- **OMPL checks edges at discrete steps.** `longest_valid_segment_fraction` is relative to the state-space size, so for a long-reach arm a step may jump over a thin rod. Lower it and measure the planning time.
- **`computeCartesianPath` returns a fraction.** A value of 0.6 is a partial path that executes happily if you do not check it.
- **Time-optimal parameterisation deviates from waypoints** by up to its path tolerance, 0.1 rad by default, after collision checking. Reduce it in tight spaces.
- **Random planners give a different path each time.** For production cells use Pilz, or plan once, review and replay.
- **LMA kinematics was removed**; configs that name it must move to KDL, TRAC-IK or pick_ik.

## Verify

- Run 200 plans between random reachable poses in the real scene: report the success rate, median and 95th percentile time.
- Re-check each trajectory for collisions at a resolution five times finer than the planner's.
- In simulation, block the arm during execution; the controller aborts on path tolerance and MoveIt reports failure.
- Compare commanded and measured joint tracking on hardware at each new speed step.

## References

- [MoveIt migration notes](https://github.com/moveit/moveit2/blob/main/MIGRATION.md)
- [Time parameterisation](https://moveit.picknik.ai/main/doc/examples/time_parameterization/time_parameterization_tutorial.html)
- [OMPL settings in MoveIt](https://moveit.picknik.ai/main/doc/examples/ompl_interface/ompl_interface_tutorial.html)
