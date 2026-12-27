---
name: model-robot-dynamics
description: Build, identify and validate a rigid-body dynamics model for feedforward, gravity compensation or simulation. Use when an arm sags with gravity compensation on, when computed torque makes tracking worse, when Pinocchio or KDL torques disagree with measured motor current, or when link inertias from CAD are not trusted.
license: MIT
metadata:
  subcategory: kinematics
  technologies: pinocchio, python, c++
  stage: implement
  level: senior
  environment: any
  tools: pinocchio, numpy
  outputs: dynamics model, identified parameters, validation report
  related: describe-robots-with-urdf, solve-inverse-kinematics, implement-force-and-impedance-control, design-lqr-and-mpc-controllers
  version: '1.0'
  provenance: original
---

# Model robot dynamics

End state: predicted joint torque explains measured torque on motions the model was not fitted to, and you know what the residual consists of.

## Discover

- What does "measured torque" mean here: a joint torque sensor, or motor current times a constant and gear ratio? The second includes friction and rotor inertia, which a URDF does not.
- Gear ratio N and rotor inertia per joint. Reflected inertia is N squared times rotor inertia; at 100 to 1 it commonly exceeds that of the link.
- Mounting orientation. A wall-mounted arm with default gravity gives plausible-looking but wrong torques.

## Workflow

1. **Load and add what the URDF omits**:

   ```python
   import numpy as np
   import pinocchio as pin

   model = pin.buildModelFromUrdf("robot.urdf")
   model.armature = np.asarray(ROTOR_INERTIA) * np.asarray(GEAR_RATIO) ** 2
   data = model.createData()

   def torque(q, v, a):
       return (pin.rnea(model, data, q, v, a)
               + VISCOUS * v + COULOMB * np.tanh(v / 0.01))
   ```

   Pass a rotated `model.gravity.linear` for other mountings.
2. **Check signs and gravity alone first.** Hold static poses and compare with `pin.computeGeneralizedGravity`. Approach each pose from both directions and average: the difference between the two readings is twice the Coulomb friction.
3. **Separate friction**: single-joint constant-velocity sweeps in both directions at 6 to 10 speeds, fitted to Coulomb plus viscous terms. Repeat warm, because grease viscosity can change the result considerably in the first half hour.
4. **Identify inertial parameters** with the regressor, `pin.computeJointTorqueRegressor`, on periodic excitation trajectories. The regressor is rank deficient, so solve for base parameters or regularise towards CAD values. Constrain each link to physical consistency, or the fit may return negative masses.
5. **Filter without phase shift.** Low-pass position forwards and backwards offline, then differentiate; apply the same filter to torque. Double-differentiated raw encoder data ruins the regression.
6. **Validate on a different trajectory**, then use the model as feedforward with feedback gains unchanged, and lower those gains afterwards.

## Pitfalls

- **`pin.crba` fills only the upper triangle** of the mass matrix. Mirror it before inverting or taking eigenvalues.
- **Floating-base models have `nq` different from `nv`**: 7 numbers for the base pose and 6 for its velocity. Use `pin.integrate` and `pin.difference` instead of adding, and note that base velocity is in the local frame with quaternion order x, y, z, w.
- **`tanh` friction gives no holding force at zero speed.** Feeding it from measured velocity creates chatter; use the commanded velocity.
- **An unmodelled payload looks like bad identification.** Add cables, hoses and gripper, or fit the payload as a separate link.
- **Torque constants drift with temperature.** An error proportional to load across all poses points there, not at the masses.
- **Coordinates and joint order** in the library may differ from the driver's. Print `model.names` and map explicitly.

## Verify

- On held-out motion, plot measured against predicted torque per joint and report the RMS residual as a share of peak torque. Residual that follows velocity sign is friction; residual that follows acceleration is inertia.
- `M` is symmetric positive definite over 1,000 random configurations.
- In simulation with zero friction and zero input, total energy stays constant apart from integration error.
- Test gravity compensation on the robot at reduced torque limits, with brakes proven to hold and a person at the stop button, starting from a pose where a fall is harmless. Released by hand, the arm stays put.

## References

- [Pinocchio documentation and examples](https://github.com/stack-of-tasks/pinocchio/blob/devel/README.md)
- [Modern Robotics textbook](https://modernrobotics.northwestern.edu)
- [Underactuated Robotics, MIT](https://underactuated.mit.edu/lqr.html)
