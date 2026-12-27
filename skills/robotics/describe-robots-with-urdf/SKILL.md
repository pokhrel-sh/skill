---
name: describe-robots-with-urdf
description: Write URDF and xacro models whose masses, inertias, limits and collision shapes survive simulation, planning and control. Use when a model explodes or jitters in simulation, when KDL warns that the root link has an inertia, when joints refuse to move because of limits, or when meshes appear at 1000 times their size. Includes a checker for physically impossible inertias.
license: MIT
metadata:
  subcategory: kinematics
  technologies: urdf, xacro, ros2
  stage: implement
  level: mid
  environment: any
  tools: xacro, check_urdf, rviz, python
  outputs: validated URDF, inertia report
  related: model-robot-dynamics, simulate-robots-in-gazebo, plan-motions-with-moveit, manage-robot-transforms-with-tf2
  version: '1.0'
  provenance: original
---

# Describe robots with URDF

End state: one source model that renders, collides, plans and simulates correctly, with inertial values a real object could have.

## Workflow

1. **Set conventions before geometry.** Metres, kilograms, radians, x forward, z up. `base_link` is the root, and gets an inertia-free parent such as `base_footprint` or `world`. KDL ignores inertia on the root link and says so in a warning that people learn to skip.
2. **Generate with xacro and do not commit the expanded file.** Validate the expanded file: `xacro robot.urdf.xacro > robot.urdf && check_urdf robot.urdf`. Neither tool looks at physics.
3. **Give every moving link an `inertial`** with its origin at the centre of mass, and the tensor expressed about that point. CAD tools often export the tensor about the part origin, which is larger and wrong here.
4. **Run the bundled check** on the expanded file:

   ```bash
   python3 scripts/check_urdf_inertia.py robot.urdf
   ```

   It flags missing or zero mass, tensors that are not positive definite, violations of the triangle inequality, and links whose implied size does not match a compact body. Exit status is 1 when it finds an error, so it fits in CI.
5. **Use separate collision geometry**: boxes, cylinders and spheres, or a convex hull per link. Visual meshes in collision tags cost planning time and create contact jitter.
6. **Fill in the limits.** `revolute` and `prismatic` need `effort` and `velocity` as well as positions. Recent ros2_control enforces command limits by default, so `velocity="0"` copied from a template means a joint that never moves.
7. **Verify motion in RViz** with `joint_state_publisher_gui`. Drive each joint to both ends and look for reversed axes and links that detach.

## Decisions

- Wheels and joints without stops: `continuous`. A `revolute` with huge limits breaks angle wrapping in planners.
- Need quaternions, capsules or acceleration and jerk limits: `<robot version="1.2">`, supported by the parser in Lyrical. RViz did not draw capsules at that release, so do not use them for visuals.
- Closed kinematic chains: URDF is a tree. Describe the loop in SDF or MJCF, or cut it and add a constraint in the simulator.
- A sensor mount that must survive conversion to SDF: set `preserveFixedJoint`, because fixed joints are otherwise merged into the parent and the frame disappears.

## Pitfalls

- **STL files carry no unit.** A model exported in millimetres needs `scale="0.001 0.001 0.001"`. The visual fix does not correct inertias, which scale with length squared.
- **Tiny placeholder inertias are the usual cause of explosions.** `ixx="1e-6"` on a 5 kg link gives enormous angular accelerations at any realistic time step.
- **Large inertia ratios between neighbours**, beyond roughly 100 to 1, make iterative solvers wobble even with correct numbers. Merge the small link or raise solver iterations.
- **Mimic joints are not enforced by every consumer.** Check the simulator and the controller separately.
- **Reflected rotor inertia is not in the URDF.** With high gear ratios it dominates the link; model it in the dynamics layer.

## Verify

- `check_urdf` prints the expected tree with one root, and the inertia script reports no errors.
- The summed mass agrees with a scale to within a few percent.
- Dropped in simulation with controllers off, the robot settles and stays still for 30 simulated seconds.
- The collision view in RViz encloses the visual view, with no permanent self-collision at the home pose.
- Measured tool position on the real arm at three joint configurations matches forward kinematics. Move there in reduced-speed mode with the enabling device held.

## References

- [URDF tutorials](https://docs.ros.org/en/jazzy/Tutorials/Intermediate/URDF/URDF-Main.html)
- [Physical and collision properties in URDF](https://docs.ros.org/en/jazzy/Tutorials/Intermediate/URDF/Adding-Physical-and-Collision-Properties-to-a-URDF-Model.html)
- [urdfdom parser](https://github.com/ros/urdfdom)
