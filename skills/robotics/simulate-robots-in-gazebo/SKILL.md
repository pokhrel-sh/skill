---
name: simulate-robots-in-gazebo
description: Set up Gazebo (gz sim) with ROS 2 for a robot, including version pairing, bridges, ros2_control, sensors and headless CI. Use when migrating from Gazebo Classic, when sensors publish nothing, when the bridge shows topics without data, when the robot slides or shakes, or when headless runs fail for lack of a display. Not for GPU-parallel training; see simulate-robots-in-isaac-sim.
license: MIT
metadata:
  subcategory: simulation
  technologies: gazebo, ros2, sdf, ros_gz
  stage: test
  level: mid
  environment: linux
  tools: gz sim, ros_gz_bridge, gz_ros2_control
  outputs: world and model files, bridge configuration, headless test
  related: describe-robots-with-urdf, close-sim-to-real-gap, write-ros2-control-hardware-interfaces, simulate-robots-in-isaac-sim
  version: '1.0'
  provenance: original
---

# Simulate robots in Gazebo

End state: one command starts the simulator, spawns the robot and runs a scripted test at a known real-time factor, on a desktop and in CI.

## Choose the pairing

| ROS 2 | Gazebo from the ROS packages |
|---|---|
| Lyrical | Jetty |
| Jazzy | Harmonic |
| Humble | Fortress |

Install with `sudo apt-get install ros-$ROS_DISTRO-ros-gz`. Other pairs need extra repositories or source builds. Gazebo Classic (`gazebo`, `gazebo_ros_pkgs`) reached end of life in January 2025, and Ignition was renamed: `ign gazebo` is now `gz sim`, `IGN_*` variables are `GZ_*`, and plugin names moved to `gz::sim`.

## Workflow

1. **Load the systems the world needs.** On Harmonic and earlier, a world that defines any plugin gets none of the defaults; from Ionic on, the default list is added to yours. The sensors system must be named either way. Without it, lidars and cameras exist but publish nothing:

   ```xml
   <plugin filename="gz-sim-physics-system" name="gz::sim::systems::Physics"/>
   <plugin filename="gz-sim-user-commands-system" name="gz::sim::systems::UserCommands"/>
   <plugin filename="gz-sim-scene-broadcaster-system" name="gz::sim::systems::SceneBroadcaster"/>
   <plugin filename="gz-sim-sensors-system" name="gz::sim::systems::Sensors">
     <render_engine>ogre2</render_engine>
   </plugin>
   <plugin filename="gz-sim-imu-system" name="gz::sim::systems::Imu"/>
   ```

   IMU, contact and force-torque sensors each have their own system.
2. **Set paths**: `GZ_SIM_RESOURCE_PATH` must contain the parent directory of the package that `model://` or `package://` URIs refer to.
3. **Bridge only what you use**, with an explicit direction:

   ```yaml
   - ros_topic_name: /clock
     gz_topic_name: /clock
     ros_type_name: rosgraph_msgs/msg/Clock
     gz_type_name: gz.msgs.Clock
     direction: GZ_TO_ROS
   - ros_topic_name: /scan
     gz_topic_name: /scan
     ros_type_name: sensor_msgs/msg/LaserScan
     gz_type_name: gz.msgs.LaserScan
     direction: GZ_TO_ROS
   ```

4. **Attach controllers** with the `gz_ros2_control-system` plugin and `gz_ros2_control/GazeboSimSystem` as the hardware. Every ROS node sets `use_sim_time: true`.
5. **Run headless**: `gz sim -s -r --headless-rendering WORLD.sdf`. `-s` is server only and `-r` starts unpaused. The flag uses EGL and works only with `ogre2`.
6. **Isolate parallel CI jobs** with a distinct `GZ_PARTITION` and `ROS_DOMAIN_ID` each, or they hear one another.

## Finding a missing topic

Check in this order: `gz topic -l` (does the sensor exist), `gz topic -e -t /scan` (does it publish), then `ros2 topic info -v /scan` (does the bridge exist), then QoS. A Gazebo message type that does not match the bridge entry creates the topic on the ROS side without data.

## Pitfalls

- **Starting paused looks like a broken simulation**: controllers cannot be spawned, because time stands still.
- **Frame names on sensor messages** come out as `model/link/sensor` unless you set `gz_frame_id` in the sensor.
- **The position interface in gz_ros2_control uses a proportional gain of 0.1** to make a velocity, so joints lag the command. Take that lag out before blaming your controller.
- **Slipping or creeping wheels** usually mean a mesh collider or wrong friction direction. Use a sphere or cylinder.
- **A larger step size makes contact unstable** long before it makes the run fast. Reduce sensor rate and resolution first.
- **Two `/clock` publishers**, for instance a bag replay plus the simulator, make time run backwards.

## Verify

- `gz topic -e -t /stats -n 1` reports the real-time factor. Record it, and fail CI if it falls below the value that the timeouts assume.
- The robot stands for 60 simulated seconds with controllers active and drifts less than 1 cm.
- A known velocity for ten seconds gives the matching displacement in ground truth and in odometry.
- The scripted scenario passes 20 consecutive headless runs. Flaky timing is a test defect to fix now.

## References

- [Installing Gazebo with ROS](https://gazebosim.org/docs/latest/ros_installation/)
- [ros_gz_bridge](https://github.com/gazebosim/ros_gz/blob/ros2/ros_gz_bridge/README.md)
- [gz_ros2_control](https://control.ros.org/rolling/doc/gz_ros2_control/doc/index.html)
- [Migration from Ignition](https://gazebosim.org/docs/latest/migration_from_ignition/)
