---
name: solve-inverse-kinematics
description: Compute joint angles for a target tool pose with analytic, damped least squares or optimisation-based solvers, and handle singularities, limits and redundancy. Use when IK returns no solution for reachable poses, when joint speeds spike near a straight elbow, when the arm flips between configurations, or when choosing KDL, TRAC-IK or pick_ik.
license: MIT
metadata:
  subcategory: kinematics
  technologies: python, c++, moveit
  stage: implement
  level: senior
  environment: any
  tools: numpy, pinocchio, moveit
  outputs: IK solver, reachability and continuity tests
  related: model-robot-dynamics, plan-motions-with-moveit, describe-robots-with-urdf, choose-optimization-algorithms
  version: '1.0'
  provenance: original
---

# Solve inverse kinematics

End state: a solver that reports honestly when a pose is out of reach, returns solutions close to the current posture, and never asks for more joint speed than the arm has.

## Decisions

| Situation | Method |
|---|---|
| 6 axes with a spherical wrist | Closed form. It returns all branches, up to 8, so you choose the nearest |
| Streaming Cartesian control | Differential IK with damping, one step per cycle |
| 7 or more axes | Numerical, with the null space used for posture |
| Extra goals such as clearance or gaze | Optimisation (`pick_ik` with cost terms, or a QP) |
| KDL fails often in MoveIt | Try TRAC-IK or `pick_ik/PickIkPlugin` before writing your own; KDL handles joint limits poorly |

## Workflow

1. **Prove forward kinematics** against the real or simulated arm at several poses. A wrong tool offset looks exactly like an IK bug.
2. **Define the error on the manifold.** Position difference, plus the rotation vector of `R_target @ R_current.T`. Subtracting Euler angles or quaternion components gives wrong directions beyond small angles.
3. **Take damped steps**:

   ```python
   import numpy as np

   def dls_step(J, err, lam_max=0.1, sigma_min=0.05, dq_max=0.2):
       U, s, Vt = np.linalg.svd(J, full_matrices=False)
       ratio = min(s[-1] / sigma_min, 1.0)
       lam2 = (1.0 - ratio ** 2) * lam_max ** 2
       dq = Vt.T @ ((s / (s ** 2 + lam2)) * (U.T @ err))
       peak = np.max(np.abs(dq))
       return dq * min(1.0, dq_max / peak) if peak > 0 else dq
   ```

   Damping only switches on near a singularity, so accuracy elsewhere is untouched.
4. **Scale the rows.** Metres and radians are not comparable. Multiply angular rows by a length around the size of the tool, or orientation error dominates the solution.
5. **Seed from the current joint state**, then retry from random seeds only if that fails. For a path, seed each point from the previous solution.
6. **Use redundancy** with the projector `(I - pinv(J) @ J) @ dq0`, where `dq0` pulls towards mid-range. Compute the pseudo-inverse with the same damping, or the projector leaks into the task.
7. **Validate the answer**: run it through forward kinematics, check limits and collision, then compare with the seed. A joint change above a set threshold is a branch flip and must be rejected during streaming.

## Pitfalls

- **Clamping joints after solving moves the tool off target** without any error being raised. Remove the saturated joint from the Jacobian and solve again.
- **Clipping each joint velocity separately changes the direction of motion.** Scale the whole vector, as above.
- **"No solution" may mean a collision or tolerance failure.** In MoveIt, repeat with `avoid_collisions` off to tell them apart.
- **Fewer than 6 axes cannot meet a full pose.** Set the rotation weight low, or solve for position plus one axis; otherwise solvers always time out.
- **Two quaternions represent one rotation.** Without flipping the sign to the shorter arc, the wrist goes the long way round.
- **Manipulability has mixed units**, so its value cannot be compared between robots. Threshold the smallest singular value of the scaled Jacobian.

## Verify

- Sample 10,000 random joint vectors within limits, compute their poses and solve back. Report the success rate and the 99th percentile solve time, with failures plotted by location.
- Compare the analytic Jacobian with central differences at 100 random configurations.
- Trace a straight line that passes near the elbow and wrist singularities in simulation; peak joint speed stays below the limit.
- On hardware, start with the emergency stop tested, velocity override at 10 percent and the cell empty, and only then run the same line.

## References

- [Modern Robotics, numerical inverse kinematics](https://modernrobotics.northwestern.edu/nu-gm-book-resource/6-2-numerical-inverse-kinematics-part-1-of-2/)
- [pick_ik solver for MoveIt](https://github.com/PickNikRobotics/pick_ik)
- [Pinocchio](https://github.com/stack-of-tasks/pinocchio)
