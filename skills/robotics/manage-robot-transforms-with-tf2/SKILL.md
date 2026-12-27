---
name: manage-robot-transforms-with-tf2
description: Build a consistent tf2 frame tree and look up transforms at the right time. Use on "Lookup would require extrapolation into the future", "Could not find a connection between", TF_OLD_DATA warnings, sensor data smeared while the robot turns, or a robot that jumps between two poses in RViz. Not for estimating the pose itself; see localize-robots-in-known-maps.
license: MIT
metadata:
  subcategory: ros
  technologies: ros2, tf2, c++, python
  stage: debug
  level: mid
  environment: linux
  tools: tf2_ros, tf2_tools, rviz
  outputs: frame tree diagram, corrected broadcasters, stamped lookups
  related: describe-robots-with-urdf, calibrate-robot-sensors, validate-robot-sensor-fusion, localize-robots-in-known-maps
  version: '1.0'
  provenance: original
---

# Manage robot transforms with tf2

End state: a single connected tree, one publisher per edge, and every lookup made at the timestamp of the data it transforms.

## Discover

```bash
ros2 run tf2_tools view_frames
ros2 run tf2_ros tf2_monitor map base_link
ros2 run tf2_ros tf2_echo odom base_link
ros2 topic info /tf --verbose
```

`view_frames` writes a PDF with the broadcaster, rate and buffer length for each edge. Read the ages: an edge that is hundreds of milliseconds old is the cause of most extrapolation errors.

## Workflow

1. **Fix the ownership of each edge.** REP 105 gives `map` to `odom` to `base_link`. The odometry source publishes `odom` to `base_link`, continuous and allowed to drift. The localiser publishes the *correction* `map` to `odom`, which may jump. No node should publish `map` to `base_link` directly, because a frame has one parent.
2. **Publish fixed geometry from the URDF** through `robot_state_publisher`. For one-off mounts use named arguments, since the positional form was easy to get wrong in its angle order:

   ```bash
   ros2 run tf2_ros static_transform_publisher --x 0.12 --z 0.30 --yaw 1.5708 --frame-id base_link --child-frame-id laser
   ```

3. **Look up at the data's stamp**, with a timeout, and handle the exception by dropping that message:

   ```python
   from rclpy.duration import Duration
   from tf2_ros import TransformException

   def on_scan(self, msg):
       try:
           tf = self.buffer.lookup_transform(
               "odom", msg.header.frame_id, msg.header.stamp,
               timeout=Duration(seconds=0.05))
       except TransformException as ex:
           self.get_logger().warn(str(ex), throttle_duration_sec=1.0)
           return
       self.process(msg, tf)
   ```

4. **Use a message filter** (`tf2_ros::MessageFilter`) when data regularly arrives before its transform. It queues instead of blocking an executor thread.
5. **For motion between two times**, use the six-argument lookup with `odom` as the fixed frame. That is how to deskew, and how to compare an object seen now with one seen 100 ms ago.

## Reading the error

| Message | Usual cause |
|---|---|
| Extrapolation into the future, by a few ms | Data beat the transform; add a timeout |
| Extrapolation into the future, by seconds | Two machines with different clocks, or one node not on sim time |
| Extrapolation into the past | Processing is slower than the 10 s default buffer, or the bag looped |
| Could not find a connection between | Two trees; compare names for a missing namespace or a typo |
| TF_OLD_DATA | Time went backwards, or two nodes publish the same edge |

## Pitfalls

- **Asking for "latest" hides the bug.** Time zero always succeeds, and misplaces the scan by speed times latency. At 1 rad/s and 100 ms, a wall 5 m away shifts by 0.5 m.
- **In `rclpy`, a lookup timeout inside a callback can never be satisfied by default.** `TransformListener` does not spin its own thread unless you pass `spin_thread=True`, so the wait blocks the executor that would deliver the transform. The C++ listener spins its own.
- **Latest lookups keep returning the last pose after a broadcaster dies.** Check the age of the returned stamp before driving on it.
- **Camera images use the optical convention**: z forward, x right, y down. A camera without a separate `_optical_frame` gives points that are rotated by 90 degrees twice.
- **Quaternion order differs by library**: ROS messages are x, y, z, w, while the Eigen constructor takes w first.

## Verify

- `view_frames` shows a single root and no edge with two broadcasters.
- Rotate the robot in place slowly inside an area cleared of people, with the emergency stop in hand, and view the accumulated scan in `odom`. Walls stay thin.
- Kill the odometry node: consumers report stale transforms within their threshold.
- Replay a bag twice with `--clock`, resetting the nodes in between; no TF_OLD_DATA appears.

## References

- [Debugging tf2 problems](https://docs.ros.org/en/jazzy/Tutorials/Intermediate/Tf2/Debugging-Tf2-Problems.html)
- [REP 105, coordinate frames for mobile platforms](https://www.ros.org/reps/rep-0105.html)
- [Nav2 transform synchronisation strategy](https://docs.nav2.org/rolling/configuration_and_development/tf_synchronization_strategy/)
