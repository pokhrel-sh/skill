---
name: build-robot-perception-pipelines
description: Build on-robot perception that keeps stamps, frames and latency under control from sensor driver to world-frame objects. Use when detections lag behind the robot, when 3D boxes smear or shift during turns, when synchronised camera and lidar callbacks never fire, or when the detector is fast alone and slow on the robot. Not for model training; see train-object-detectors.
license: MIT
metadata:
  subcategory: systems
  technologies: ros2, opencv, pcl, python, c++
  stage: implement
  level: senior
  environment: linux
  tools: ros2 cli, ros2_tracing, rviz
  outputs: perception graph, latency budget, bag-based regression test
  related: build-realtime-vision-pipelines, calibrate-robot-sensors, track-multiple-objects, deploy-vision-models-to-edge, manage-robot-transforms-with-tf2
  version: '1.0'
  provenance: original
---

# Build robot perception pipelines

End state: each output carries the capture time of its input, sits correctly in the world while the robot moves, and stays within a latency budget under full system load.

## Workflow

1. **Stamp at capture.** Use a hardware trigger or the sensor's own clock, synchronised with PTP. The next best is the driver's receive time minus the measured exposure and transfer delay. Copy `header.stamp` unchanged through every stage; a node that restamps with `now()` destroys the only way to correct motion.
2. **Write the latency budget** per stage, from exposure to published object. Work back from motion: at 1 m/s, 100 ms is 10 cm of error in the robot frame.
3. **Transform at the capture time**, into `odom` for tracking and `map` only for storage. `map` jumps when localisation corrects itself, and a tracker reads that as every object moving at once.
4. **Drop, do not queue.** Subscribe with best effort and depth 1 ahead of the slow stage, and process the newest frame. A reliable queue of 10 at 10 Hz is up to one second of hidden delay.
5. **Synchronise sensors deliberately.**

   | Case | Approach |
   |---|---|
   | Same trigger, identical stamps | `TimeSynchronizer` |
   | Similar rates, free-running | `ApproximateTimeSynchronizer`, with slop below half the shorter period |
   | Fast lidar, slow detector | Run separately; look up the cloud nearest the image stamp in a `Cache` |

6. **Fuse at object level first.** Take lidar points inside the detection mask, use a robust statistic such as the lower quartile of depth, then track in 3D. A mean over the box mixes in background.
7. **Avoid copies.** Compose driver, rectification and detector in one process, or use the GPU buffer support in Lyrical, before optimising the network itself.
8. **Couple to motion last.** Run in shadow mode, with outputs logged and not consumed. When they first feed the planner, cap the speed, keep the independent protective stop armed, and have a spotter hold the stop button.

## Pitfalls

- **A synchroniser that never fires** has mismatched QoS, clocks that differ, or a slop smaller than the real offset. It gives no message. Print the stamp difference of both topics first.
- **Depth and colour are registered only at the calibrated resolution.** Resizing or cropping an image without scaling `camera_info` shifts every point sideways, in proportion to distance.
- **A letterboxed network input** needs the padding removed from boxes before projection. Forgetting it looks like bad extrinsics.
- **Average frame rate hides stalls.** Thermal throttling arrives after ten minutes on small computers, so short benchmarks mislead.
- **PCL voxel filters overflow** when the cloud is wide and the leaf is small: the warning "Leaf size is too small for the input dataset" means the cloud passed through unfiltered.
- **No detection and no camera look alike downstream.** Publish an empty result with a stamp for each processed frame, so that silence always means a fault.

## Verify

- Plot `now - header.stamp` at the output for 30 minutes under full load; report median, 99th percentile and maximum against the budget.
- Rotate in place at the highest yaw rate past a fixed post in simulation, or in a cleared area with the stop tested. Its position in `odom` stays within a radius you specified.
- Replay a labelled bag in CI and compare precision and recall per distance band, plus latency, with the previous release.
- Unplug, cover and freeze each sensor in turn: the output changes to a stated fault within the deadline.

## References

- [message_filters](https://github.com/ros2/message_filters)
- [About tf2](https://docs.ros.org/en/jazzy/Concepts/Intermediate/About-Tf2.html)
- [ros2_tracing](https://github.com/ros2/ros2_tracing)
- [image_pipeline](https://github.com/ros-perception/image_pipeline)
