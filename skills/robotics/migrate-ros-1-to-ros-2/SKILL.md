---
name: migrate-ros-1-to-ros-2
description: Move a ROS 1 robot to ROS 2 in stages, using a bridge or a recorded-bag comparison, without losing a working robot midway. Use when a Noetic codebase is stuck on Ubuntu 20.04, when planning a catkin to ament port, or when ros1_bridge will not build on Ubuntu 24.04. Not for upgrades between ROS 2 distributions.
license: MIT
metadata:
  subcategory: ros
  technologies: ros1, ros2, c++, python
  stage: migrate
  level: senior
  environment: linux
  tools: ros1_bridge, rosbags, colcon
  outputs: migration inventory, ported packages, bag-based equivalence tests
  related: structure-ros-2-packages-and-nodes, configure-ros-2-qos-and-dds, write-ros-2-lifecycle-and-launch, analyze-ros-bags
  version: '1.0'
  provenance: original
---

# Migrate ROS 1 to ROS 2

End state: each node runs on ROS 2 with outputs shown equivalent on recorded data, and the ROS 1 stack can be restored until the last hardware node has moved.

## Discover

- List every package with its upstream: ported already, replaced (`move_base` by Nav2, `moveit` by MoveIt 2, `ros_control` by ros2_control), or yours to port. Replaced packages need reconfiguration, not porting, and usually take longest.
- Search for `dynamic_reconfigure`, `nodelet`, `latch`, `/use_sim_time`, `ros::param` on global names, and `header.seq`. Each one is a design change rather than a rename.
- Record bags covering normal and fault behaviour now, while the old robot still works. They become the test suite.

## Decisions

| Constraint | Route |
|---|---|
| Robot must keep operating during the port | Bridge, moving one subsystem at a time |
| Small stack, downtime acceptable | Port everything against bags, then switch once |
| Target is Jazzy or Lyrical | No bridge on Ubuntu 24.04 or later. Run Humble as the bridge stage, or go straight across using bags |

`ros1_bridge` needs both ROS versions on one OS: Ubuntu 20.04, or 22.04 with ROS 1 built from source. Noetic itself has been end-of-life since May 2025, so budget for the bridge host as temporary and isolated from the internet.

## Workflow

1. **Port interfaces first.** Field names must be lower snake case, `time` becomes `builtin_interfaces/Time`, and `Header.seq` is gone. Custom types need the bridge built from source with both workspaces sourced.
2. **Extract logic into libraries that include no ROS header** while still on ROS 1, and test them there. The later port then only touches thin wrappers.
3. **Port leaf consumers, then algorithms, then drivers.** Loggers and visualisers fail harmlessly; motor drivers do not.
4. **Translate the semantics, not the syntax**:
   - latched publisher: reliable and transient-local QoS on both ends
   - global parameter server: parameters owned by a node, declared before use
   - `dynamic_reconfigure`: `add_on_set_parameters_callback`
   - nodelet: component
   - `ros::Time(0)` in a lookup: `tf2::TimePointZero`
5. **Convert the bags** without either ROS installed: `rosbags-convert --src old.bag --dst old_ros2`, after `rosbag reindex` for unindexed files.
6. **Compare outputs** of both stacks on the same bag, matched by header stamp, with a tolerance per topic.
7. **Move actuators last.** Before the first powered run, put wheels off the ground or the arm in reduced-speed mode, and confirm that the hardware emergency stop cuts power with the ROS 2 stack killed.

## Pitfalls

- **The dynamic bridge only bridges a topic with a live subscriber on the far side.** `ros2 topic echo` fails with "Could not determine the type" unless you pass the type explicitly.
- **Default queue behaviour differs.** ROS 1 TCP hid slow consumers. A ROS 2 keep-last queue of 10 drops the oldest without telling you.
- **`use_sim_time` is now per node.** One node left on wall time produces extrapolation errors in everyone else's logs.
- **A command timeout implemented in a ROS 1 base driver may vanish** when you adopt a replacement. Check `cmd_vel` staleness handling explicitly.
- **Naive ports of messages holding arrays of structs** get far slower to serialise than under ROS 1.

## Verify

- The bag suite passes for each ported node before its ROS 1 twin is disabled.
- `ros2 param get use_sim_time` across all nodes (Lyrical accepts it without a node name) returns one value.
- Unplug the network between controller and driver mid-motion at low speed; the robot stops within the documented time.
- Switching back to the ROS 1 image takes minutes and has been rehearsed.

## Rollback

Keep the ROS 1 disk image and firmware pair until the new stack has completed a full operating cycle. If driver firmware changes for ROS 2, confirm that it can be flashed back first.

## References

- [Migrating from ROS 1](https://docs.ros.org/en/jazzy/How-To-Guides/Migrating-from-ROS1.html)
- [ros1_bridge supported platforms](https://github.com/ros2/ros1_bridge/blob/master/README.md)
- [rosbags documentation](https://ternaris.gitlab.io/rosbags/)
