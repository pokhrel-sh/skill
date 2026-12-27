---
name: write-ros-2-lifecycle-and-launch
description: Bring a ROS 2 system up and down in a known order with managed lifecycle nodes, launch event handlers and parameter files that really apply. Use when nodes race at startup, when parameters in YAML are silently ignored, when a sleep in a launch file hides an ordering bug, or when "Unable to parse the value of parameter robot_description as yaml" appears.
license: MIT
metadata:
  subcategory: ros
  technologies: ros2, python, c++
  stage: implement
  level: mid
  environment: linux
  tools: ros2 launch, ros2 lifecycle
  outputs: launch files, lifecycle nodes, parameter files
  related: structure-ros-2-packages-and-nodes, design-robot-safety-monitoring, write-ros2-control-hardware-interfaces, describe-robots-with-urdf
  version: '1.0'
  provenance: original
---

# Write ROS 2 lifecycle nodes and launch files

End state: activation happens because a dependency is ready, not because three seconds passed, and shutting down leaves actuators in a defined state.

## Workflow

1. **Decide which nodes deserve a lifecycle**: those that own hardware, hold large resources, or must not publish until others are ready. Pure converters do not.
2. **Put work in the right transition.**

   | Transition | Belongs here | Must not happen |
   |---|---|---|
   | `on_configure` | read parameters, open the device, allocate, create publishers | motion, or enabling a drive |
   | `on_activate` | start streaming, enable outputs | slow I/O that blocks the manager |
   | `on_deactivate` | command zero, disable outputs | freeing resources needed to reactivate |
   | `on_cleanup` | release what configure acquired | leaving a handle open |
   | `on_error` | force a safe output, then return success only if recovery is real | throwing |

3. **Chain on state, not time**:

   ```python
   from launch import LaunchDescription
   from launch.actions import EmitEvent, RegisterEventHandler
   from launch.events import matches_action
   from launch_ros.actions import LifecycleNode, Node
   from launch_ros.event_handlers import OnStateTransition
   from launch_ros.events.lifecycle import ChangeState
   from lifecycle_msgs.msg import Transition


   def generate_launch_description():
       driver = LifecycleNode(package="foo_driver", executable="driver",
                              name="driver", namespace="", output="screen")
       planner = Node(package="foo_planner", executable="planner")

       def change(transition):
           return EmitEvent(event=ChangeState(
               lifecycle_node_matcher=matches_action(driver),
               transition_id=transition))

       return LaunchDescription([
           RegisterEventHandler(OnStateTransition(
               target_lifecycle_node=driver, goal_state="inactive",
               entities=[change(Transition.TRANSITION_ACTIVATE)])),
           RegisterEventHandler(OnStateTransition(
               target_lifecycle_node=driver, goal_state="active",
               entities=[planner])),
           driver,
           change(Transition.TRANSITION_CONFIGURE),
       ])
   ```

   Register handlers before the action that triggers them, or a fast node transitions before anyone listens.
4. **Match parameter files by fully qualified name.** The top-level key must equal the namespace and node name, or be `/**`. A remapped `name=` in launch changes the key it needs.
5. **Wrap generated strings**: `ParameterValue(Command(["xacro ", path]), value_type=str)`. Without it, launch tries to interpret the URDF as YAML.
6. **Decide on crash policy per node**: `respawn=True` with `respawn_delay` for stateless ones, `on_exit=Shutdown()` for those whose loss makes the rest unsafe.

## Pitfalls

- **Only publishers are managed.** Subscriptions, services and timers keep firing while a node is inactive, so a callback that writes to a motor needs its own state check.
- **Nothing supervises a lifecycle node by default.** If the process dies, its last state is stale information. A manager with a bond, as in Nav2, notices; a launch file does not.
- **Misnamed parameter keys produce no error.** The node starts on defaults. An override for a parameter that the node never declares is ignored just as quietly.
- **Integers in YAML given to a double parameter fail at startup** with a type exception. Write `10.0`. Lyrical also accepts tags such as `!!float 10`.
- **Ctrl-C sends SIGINT, then escalates to SIGTERM after a few seconds.** A shutdown routine that ramps down slowly gets killed halfway, so the drive's own watchdog has to finish the stop.

## Verify

- `ros2 launch PACKAGE FILE --print-description` and `--show-args` succeed without starting anything.
- `ros2 param dump /NODE` matches the intended file, compared by a script for every node.
- Add an artificial 10 s delay to the driver's configure step; the system still comes up in order.
- With drives electrically disabled, send SIGKILL to the active driver and confirm that the hardware times out to a stop by itself. Repeat with power on only after that passes.
- Run configure, activate, deactivate, cleanup twenty times in a loop and check that open file descriptors stay constant.

## References

- [Managed nodes](https://docs.ros.org/en/jazzy/Tutorials/Demos/Managed-Nodes.html)
- [Using event handlers in launch](https://docs.ros.org/en/jazzy/Tutorials/Intermediate/Launch/Using-Event-Handlers.html)
- [Managed node design](https://design.ros2.org/articles/node_lifecycle.html)
