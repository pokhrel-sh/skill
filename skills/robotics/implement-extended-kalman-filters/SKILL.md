---
name: implement-extended-kalman-filters
description: Derive, code and check an extended or error-state Kalman filter for robot state estimation. Use when a filter diverges after a turn, when covariance goes negative or shrinks to nothing, when heading jumps by 2 pi, when delayed measurements are fused as if they were new, or when tuning Q and R by guesswork. Not for configuring robot_localization or judging a finished fusion stack; see validate-robot-sensor-fusion.
license: MIT
metadata:
  subcategory: estimation
  technologies: python, c++
  stage: implement
  level: senior
  environment: any
  tools: numpy, scipy
  outputs: filter implementation, Jacobian tests, consistency plots
  related: validate-robot-sensor-fusion, calibrate-robot-sensors, localize-robots-in-known-maps, ensure-numerical-stability
  version: '1.0'
  provenance: original
---

# Implement extended Kalman filters

End state: a filter whose reported covariance matches its real errors, with Jacobians checked by a machine and measurements applied at the time they were taken.

## Decisions

| State contains | Form |
|---|---|
| Planar pose and velocities | Plain EKF with wrapped heading |
| 3D attitude | Error-state filter: quaternion as nominal state, 3-vector rotation error in the covariance. A 4-element quaternion in the covariance is singular |
| Strongly nonlinear measurement, small state | Unscented filter, no Jacobians needed |
| Multi-modal belief, unknown start | Particle filter |
| Loop closures or late corrections | Factor graph smoothing |

## Workflow

1. **Use IMU readings as inputs to the prediction, not as measurements**, and put gyro and accelerometer biases in the state. Otherwise the filter needs an angular acceleration model it does not have.
2. **Discretise Q with the time step.** Bias random walk variance grows with `dt`. A constant Q tuned at 100 Hz is wrong when the loop runs at 50 Hz or jitters.
3. **Write the update with gating and the Joseph form**:

   ```python
   import numpy as np
   from scipy.stats import chi2

   def update(x, P, z, h, H, R, angle_rows=(), prob=0.99):
       r = z - h
       for i in angle_rows:
           r[i] = (r[i] + np.pi) % (2 * np.pi) - np.pi
       S = H @ P @ H.T + R
       nis = float(r @ np.linalg.solve(S, r))
       if nis > chi2.ppf(prob, r.size):
           return x, P, nis, False
       K = np.linalg.solve(S, H @ P).T
       A = np.eye(x.size) - K @ H
       P = A @ P @ A.T + K @ R @ K.T
       return x + K @ r, 0.5 * (P + P.T), nis, True
   ```

   Wrap the residual, not only the state. This is the most common cause of a violent jump near 180 degrees. Wrap the state heading after the update as well.
4. **Test every Jacobian** against central differences at random states with a step near 1e-6; require relative error under 1e-5.
5. **Apply measurements at their stamp.** Keep a buffer of states and inputs for the longest sensor latency, roll back, update, and replay. At 2 m/s, treating a 200 ms old fix as current adds 0.4 m of bias.
6. **Measure R, then tune Q.** R comes from stationary and ground-truth data. Adjust Q until the innovation statistics below are right.

## Pitfalls

- **Gate lock-out.** After an overconfident period the filter rejects every correct fix as an outlier, permanently. Count consecutive rejections per sensor and inflate P or reset when the limit is reached.
- **Unobservable heading.** With one GPS antenna and no motion, yaw cannot be known, yet linearisation makes its variance shrink. Freeze yaw updates below a speed threshold, or initialise it only after movement.
- **Vendor accuracy is not a standard deviation.** GNSS errors are correlated over minutes, so fusing 10 Hz fixes as independent makes P far too small. Decimate or inflate R.
- **Adding the attitude error into the quaternion needs a covariance reset** in the error-state form; skipping it is acceptable only for small corrections.
- **Zero in the diagonal of R** gives a singular S, or a state that never moves again.
- **Float32 with large map coordinates** loses millimetres at UTM scale. Subtract a local origin first.

## Verify

- Normalised innovation squared has a mean equal to the measurement dimension. The 95 percent bounds for a single sample are 3.84, 5.99 and 7.81 for 1, 2 and 3 dimensions; about 5 percent of samples should exceed them, neither 0 nor 20.
- Innovations are white: autocorrelation at lag 1 stays within `2 / sqrt(N)`.
- In a Monte Carlo simulation of at least 50 runs, normalised estimation error squared averages the state dimension.
- Drop a sensor for 30 s: uncertainty grows, then the filter recovers on return without being reset.
- Feed the same log with shuffled arrival order; the final state agrees to numerical tolerance.

## References

- [Quaternion kinematics for the error-state Kalman filter](https://arxiv.org/abs/1711.02508)
- [A micro Lie theory for state estimation in robotics](https://arxiv.org/abs/1812.01537)
- [NumPy linear algebra reference](https://numpy.org/doc/stable/reference/routines.linalg.html)
