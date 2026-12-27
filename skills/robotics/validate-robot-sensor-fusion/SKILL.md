---
name: validate-robot-sensor-fusion
description: Judge whether a fused pose estimate can be trusted, using consistency tests, ground truth and sensor-dropout trials, and correct robot_localization settings that cause drift or oscillation. Use when odometry looks fine but navigation fails, when the filtered pose is worse than one input, or when an EKF node needs sign-off. Not for deriving a filter; see implement-extended-kalman-filters.
license: MIT
metadata:
  subcategory: estimation
  technologies: ros2, robot_localization, python
  stage: test
  level: senior
  environment: linux
  tools: evo, ros2 bag, robot_localization
  outputs: fusion validation report, corrected filter configuration
  related: implement-extended-kalman-filters, calibrate-robot-sensors, analyze-ros-bags, manage-robot-transforms-with-tf2
  version: '1.0'
  provenance: original
---

# Validate robot sensor fusion

End state: numbers for accuracy, honesty of uncertainty and behaviour under sensor loss, measured on data the tuning never saw.

## Discover

- Inputs: rate, `frame_id`, `child_frame_id` and covariance of each. A covariance of all zeros, or one constant, was never measured.
- Data lineage. If wheel odometry already uses the gyro for heading, fusing that heading and the IMU counts the same evidence twice.
- `ros2 topic echo /diagnostics --once` while the filter runs. It reports missing transforms and suspicious configuration.

## Workflow

1. **Check signs by hand before statistics.** Drive forward: x rises. Turn counter-clockwise: yaw rises and yaw rate is positive. An IMU mounted upside down fails here in ten seconds, instead of after a week of tuning.
2. **Find time offsets.** Cross-correlate yaw rate from the gyro with yaw rate from wheels or lidar during aggressive turns. A peak away from zero is a stamping error, to be repaired in the driver, not absorbed in noise.
3. **Correct the input selection** in robot_localization:
   - Fuse wheel velocities, not the integrated wheel pose.
   - Do fuse a reported zero for `vy` on a differential base; it is real information that the robot cannot slide.
   - Leave lateral IMU acceleration out on planar robots, and set `two_d_mode: true`.
   - With several absolute heading sources, keep one absolute and set `_differential: true` on the rest, or the output oscillates between them.
   - Run two instances when GPS or another jumping source is present: `odom` frame with continuous inputs only, `map` frame with everything.
4. **Collect ground truth**: motion capture, a total station, or at minimum surveyed marks revisited several times. Include the worst surface, the fastest turn and the longest featureless stretch.
5. **Compute error in two ways**:

   ```bash
   evo_ape tum truth.txt fused.txt -r trans_part --t_max_diff 0.02 -va --plot
   evo_rpe tum truth.txt fused.txt --delta 10 --delta_unit m -va
   ```

   Absolute error answers "will it arrive", relative error per 10 m answers "how fast does it drift".
6. **Test honesty**: the share of samples where error falls inside the reported 2-sigma bound. Expect about 95 percent per axis. At 60 percent the filter is overconfident, and planners that trust its covariance are wrong.
7. **Ablate.** Remove each sensor in turn from the replay. If removal improves the result, that sensor's covariance or extrinsics are wrong.

## Pitfalls

- **Alignment (`-a`) hides heading error at the start** and part of the drift. State whether it was used, and also report the unaligned end-point error.
- **Closing the loop at the start point flatters** a system with symmetric errors. Use paths with more left turns than right, and the reverse.
- **Rejection thresholds are Mahalanobis distances**, not metres. Setting them small to remove spikes starves the filter once it becomes overconfident.
- **Replaying faster than real time drops messages** when queues are short, so results change with playback rate.
- **A filter frequency far below the IMU rate** with a queue of 1 discards most samples silently; raise `imu0_queue_size`.

## Verify

- Acceptance limits for translation, heading and 2-sigma coverage are written before the run and evaluated by a script on held-out bags.
- With each sensor unplugged for 30 s in replay, error stays within the budget stated for that failure, or the consumer receives a fault.
- A slow live trial with an operator at the stop control reproduces the replay error within the same limits. Drive autonomously only after this passes.

## References

- [Configuring robot_localization](https://github.com/cra-ros-pkg/robot_localization/blob/rolling-devel/doc/configuring_robot_localization.rst)
- [State estimation node parameters](https://github.com/cra-ros-pkg/robot_localization/blob/rolling-devel/doc/state_estimation_nodes.rst)
- [evo trajectory evaluation](https://github.com/MichaelGrupp/evo)
