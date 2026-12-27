---
name: calibrate-robot-sensors
description: Calibrate extrinsics, time offsets, IMU noise and wheel geometry of a robot in an order where errors do not contaminate each other. Use when lidar points do not land on camera edges, when a square path ends off target, when hand-eye calibration gives a different answer each run, or when Kalibr reports large reprojection error. Not for camera intrinsics; see calibrate-cameras.
license: MIT
metadata:
  subcategory: estimation
  technologies: kalibr, opencv, ros2, lidar, imu
  stage: implement
  level: senior
  environment: any
  tools: kalibr, opencv, direct_visual_lidar_calibration
  outputs: calibration files with uncertainty, recalibration procedure
  related: calibrate-cameras, validate-robot-sensor-fusion, implement-extended-kalman-filters, manage-robot-transforms-with-tf2
  version: '1.0'
  provenance: original
---

# Calibrate robot sensors

End state: each calibration has a value, a spread from repeated trials and an independent check, stored with serial numbers and dates.

## Workflow

Work in this order. Each stage treats the previous ones as fixed.

1. **Camera intrinsics**, with focus and zoom mechanically locked.
2. **IMU noise.** Record several hours stationary at constant temperature, compute Allan deviation, read white noise at an averaging time of 1 s, and bias random walk from the rising slope. Give the estimator 5 to 10 times those values, since vibration and temperature are absent from the bench data.
3. **Time offsets.** Estimate them jointly with camera to IMU extrinsics in Kalibr, or from cross-correlated rotation rate. An offset of 20 ms at 1 rad/s acts like 1.1 degrees of misalignment.
4. **Extrinsics**, camera to IMU, camera to lidar, and arm to camera.
5. **Wheel radius and track width**, against the now trusted lidar or motion capture.
6. **Publish** as static transforms from a generated file, never typed by hand into two places.

For Kalibr, move smoothly, excite all three rotation axes and all three translation axes, and keep the target in view. It is a ROS 1 tool: use its Docker image, and convert recordings with `rosbags-convert`.

## Hand-eye calibration

- Collect 15 to 20 poses with rotations of 30 degrees or more about at least two non-parallel axes. Pure translation, or turning about one axis only, leaves part of the answer undetermined, which explains a result that changes every run.
- `cv2.calibrateHandEye` expects gripper-to-base poses for a camera on the wrist. For a fixed camera, pass the inverse, base-to-gripper. The wrong direction returns a plausible matrix without an error.
- Solve with two methods (`CALIB_HAND_EYE_PARK` and `CALIB_HAND_EYE_DANIILIDIS`). Disagreement above a few millimetres means poor poses or poor intrinsics.
- The arm moves on its own here. Before starting the pose sequence, set reduced speed, clear the cell, check that the protective stop halts the arm, and preview every pose for collisions.

## Observability limits

| Setup | What cannot be found |
|---|---|
| Ground robot on a flat floor | Sensor height, and weakly roll and pitch; measure those by hand or with a ramp |
| Camera and IMU rotating about one axis | Translation along that axis |
| Lidar facing one flat wall | Sliding parallel to the wall |
| Wheel odometry driven only straight | Track width |

## Pitfalls

- **Low reprojection error does not prove a correct extrinsic.** A narrow set of poses fits well and extrapolates badly. Always hold out data.
- **Wheel radius changes with load and tyre pressure.** Calibrate at working weight.
- **Square-path tests must be driven both ways.** Track-width and unequal-radius errors cancel in one direction and add in the other.
- **Lidar to camera at one distance only** hides rotation error, which grows with range. Use targets at near and far distances, or a targetless tool with several scenes.
- **A knock or a loosened mount invalidates everything after step 2.** Run a cheap check at boot instead of trusting the file.

## Verify

- Repeat each calibration five times from fresh data. The spread, not the solver residual, is the uncertainty to record.
- Project lidar onto images from a held-out scene; depth edges align within 2 to 3 pixels at both 3 m and 20 m.
- Touch a marker with the tool at five places in the workspace using the hand-eye result; the residual meets the grasping tolerance.
- Drive the square clockwise and counter-clockwise; both end-point clusters centre on the start.

## References

- [Kalibr wiki](https://github.com/ethz-asl/kalibr/wiki)
- [OpenCV calibration and hand-eye functions](https://docs.opencv.org/4.x/d9/d0c/group__calib3d.html)
- [Targetless lidar to camera calibration](https://github.com/koide3/direct_visual_lidar_calibration)
