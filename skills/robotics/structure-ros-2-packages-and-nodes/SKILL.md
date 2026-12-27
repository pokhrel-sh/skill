---
name: structure-ros-2-packages-and-nodes
description: Lay out a ROS 2 workspace into interface, driver, algorithm and bringup packages, and write composable nodes with correct callback groups. Use when starting a ROS 2 repo, when a service call inside a callback hangs forever, when colcon cannot find a package or message type, or when one giant node needs splitting. Not for startup order and launch files; see write-ros-2-lifecycle-and-launch.
license: MIT
metadata:
  subcategory: ros
  technologies: ros2, c++, python, cmake
  stage: design
  level: mid
  environment: linux
  tools: colcon, rosdep, ros2 cli
  outputs: package layout, component nodes, build configuration
  related: write-ros-2-lifecycle-and-launch, configure-ros-2-qos-and-dds, migrate-ros-1-to-ros-2, build-robot-perception-pipelines
  version: '1.0'
  provenance: original
---

# Structure ROS 2 packages and nodes

End state: algorithms build and test without ROS running, messages can be depended on without dragging in drivers, and every node can run alone or inside a shared container.

## Discover

- `echo $ROS_DISTRO` and the OS release. In December 2026 the supported distributions are Humble, Jazzy and Lyrical; Kilted reached end of life on 30 November 2026.
- `colcon graph --dot` shows the dependency shape. A cycle, or a message package that depends on a driver, is the first thing to break up.
- `ros2 pkg executables PACKAGE` shows what is actually installed, as opposed to what is in the source tree.

## Workflow

1. **Split by reason to rebuild.** `foo_msgs` (interfaces only), `foo_description` (URDF, meshes), `foo_driver`, `foo_LIBRARY` (no `rclcpp` include), `foo_bringup` (launch and parameters, no code). Changing a `.msg` rebuilds every dependent, so interfaces get their own package.
2. **Put the algorithm in a plain class** that takes data and time as arguments. The node only converts messages, reads parameters and publishes.
3. **Write nodes as components**, with a constructor taking `rclcpp::NodeOptions`, and register them:

   ```cmake
   add_library(detector SHARED src/detector_node.cpp)
   target_link_libraries(detector PUBLIC
     rclcpp::rclcpp rclcpp_components::component ${sensor_msgs_TARGETS})
   rclcpp_components_register_node(detector
     PLUGIN "foo::DetectorNode" EXECUTABLE detector_node)
   ```

   `ament_target_dependencies()` has warned as deprecated since Kilted; link targets directly.
4. **Assign callback groups on purpose.** Anything that waits on a service or action result needs its client in a different group from the waiting callback, and a multi-threaded executor. Prefer `async_send_request` with a response callback, which needs neither.
5. **Resolve dependencies from the manifest**: `rosdep install --from-paths src --ignore-src -r -y`, then `colcon build --packages-up-to foo_bringup`.
6. **Compose high-bandwidth pairs** in one container with `use_intra_process_comms(true)` and publish a `std::unique_ptr`. Publishing by const reference still copies.

## Decisions

| Situation | Choice |
|---|---|
| Vendor SDK that can segfault | Separate process, so it cannot take the container down |
| Camera to detector on one machine | Same container, intra-process |
| Python and C++ halves of a pipeline | Separate processes; intra-process does not cross languages |
| Slow component starving others in a container | `component_container_isolated`, which gives each component its own executor |

## Pitfalls

- **Switching to `MultiThreadedExecutor` does not fix a service deadlock by itself.** Every entity lands in the node's default mutually exclusive group, so the response still waits for the blocked callback.
- **A callback group held only in a local variable is destroyed**, and its callbacks silently never run. Keep it as a member.
- **`--symlink-install` hides missing install rules only for files already installed.** A new launch or config file still needs a rebuild and an `install(DIRECTORY ...)` or `data_files` entry.
- **Building in a terminal with an old overlay sourced** bakes that overlay into the workspace. Source only `/opt/ros/$ROS_DISTRO` before a clean build.
- **Lyrical requires C++20.** Hard-coding `CMAKE_CXX_STANDARD 14` or 17 breaks against its headers.

## Verify

- `colcon test --packages-select foo_LIBRARY` passes on a machine with no ROS graph active.
- A clean container with only `package.xml` dependencies installed builds the workspace. This catches undeclared dependencies your laptop hides.
- `ros2 component list` shows each component loaded, and killing the driver process leaves the rest alive.
- Call the previously hanging service at 10 Hz for a minute while other callbacks run; none time out.

## References

- [Using callback groups](https://docs.ros.org/en/jazzy/How-To-Guides/Using-callback-groups.html)
- [About composition](https://docs.ros.org/en/jazzy/Concepts/Intermediate/About-Composition.html)
- [ament_cmake user documentation](https://docs.ros.org/en/jazzy/How-To-Guides/Ament-CMake-Documentation.html)
