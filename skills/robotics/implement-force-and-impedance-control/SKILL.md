---
name: implement-force-and-impedance-control
description: Implement impedance, admittance or hybrid force control for contact tasks such as polishing, insertion and hand guiding. Use when a robot bounces or shudders on contact, when a hand-guided arm drifts on its own, when force readings change with orientation, or when choosing between torque-controlled impedance and admittance on a position-controlled arm.
license: MIT
metadata:
  subcategory: control
  technologies: ros2_control, c++, python
  stage: implement
  level: senior
  environment: any
  tools: force-torque sensor, ros2 control
  outputs: compliance controller, payload calibration, contact test results
  related: model-robot-dynamics, write-ros2-control-hardware-interfaces, solve-inverse-kinematics, design-robot-safety-monitoring
  version: '1.0'
  provenance: original
---

# Implement force and impedance control

End state: the robot makes contact without bouncing on the stiffest surface in the task, keeps still when nobody touches it, and limits its force when the software is wrong.

## Decisions

| Robot offers | Use | Struggles with |
|---|---|---|
| Joint torque control, low friction | Impedance: position error in, torque out | Accuracy in free space, friction |
| Stiff position or velocity interface plus force sensor | Admittance: force in, motion out | Contact with stiff surfaces |
| Exact force along one axis | Hybrid: force on the normal, position on the tangents | Wrong surface normal |
| Occasional gentle contact | Passive compliance (spring, foam) plus slow approach | Nothing; try this first |

## Workflow

1. **Calibrate the payload.** Record the wrench in at least six orientations, fit mass, centre of mass and sensor bias by least squares, then subtract them. Taring alone is valid only for the orientation in which it was done, which explains drift after the wrist turns.
2. **Choose target dynamics** `M * a + D * v + K * x = F`. Set stiffness from allowed force divided by expected position error: 10 N at 5 mm gives 2,000 N/m. Then take damping from the ratio:

   ```python
   import math

   def damping(mass, stiffness, ratio=1.0):
       return 2.0 * ratio * math.sqrt(mass * stiffness)
   ```

   For hand guiding, stiffness is zero, so that formula gives none. Specify damping directly.
3. **Budget the delay.** Sensor filter, bus and the position loop add up. Virtual mass cannot go far below the apparent inertia of the arm: lighter feels better and is the first cause of instability in contact.
4. **Set the reference frame**: compliance in the tool frame for insertion, in the world frame for guiding.
5. **Prepare safe trials.** Limit force and speed in the robot's own safety controller, not only in ROS, use a compliant block first, stand outside the reach, and test the protective stop during a deliberate push. Then make contact at 5 mm/s or less.
6. **Raise surface stiffness** in steps: foam, wood, then steel. At each step reduce stiffness or raise virtual mass and damping until the bounce disappears.

## With the ros2_controllers admittance controller

- It is chainable: place `joint_trajectory_controller` in front, and it exports position and velocity references.
- Fill in `gravity_compensation.CoG.pos` and `CoG.force`. The latter is a weight in newtons, not a mass, and defaults to 0.0.
- `ft_sensor.filter_coefficient` is 0.05 by default, a strong exponential filter whose delay depends on the update rate. Raise it if contact rings.
- `admittance.damping_ratio` is relative to `2 * sqrt(M * S)`, so on axes with zero stiffness only `joint_damping` acts.
- A `kinematics_interface` plugin must be installed separately.

## Pitfalls

- **Contact instability is a property of robot plus environment.** A tuning proven on aluminium bounces on steel.
- **Integral force control winds up in free space** while there is nothing to push, then strikes. Enable it only after contact is detected.
- **Switching the setpoint while in contact creates a force step** of stiffness times jump. Interpolate stiffness and equilibrium.
- **Cables pulling on the sensor** produce wrench errors that depend on pose and look like bad gravity fitting.
- **Near singularities** small Cartesian forces map to large joint motion. Increase damping there, or stop compliance.
- **Sensor overload** in a crash often exceeds the rating without visible damage. Re-check zero and sensitivity after every collision.

## Verify

- With nothing touching, the pose drifts less than 1 mm in 60 s in each of six orientations.
- Hang a known weight: the measured force agrees within the sensor's stated accuracy, and deflection equals force over stiffness.
- Log contact on the stiffest surface; force settles without repeated loss of contact, and peak force stays under the limit.
- Any claim that a person may touch the robot requires measured pressure and force under ISO 10218-2:2025, assessed by a competent person. Compliance control in ROS does not provide it.

## References

- [Robotic Manipulation, force control](https://manipulation.csail.mit.edu/force.html)
- [Admittance controller](https://control.ros.org/rolling/doc/ros2_controllers/admittance_controller/doc/userdoc.html)
- [ISO 10218-2:2025](https://www.iso.org/standard/73934.html)
