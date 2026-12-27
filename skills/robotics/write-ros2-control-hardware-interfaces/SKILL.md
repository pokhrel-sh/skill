---
name: write-ros2-control-hardware-interfaces
description: Write a ros2_control hardware component that is real-time safe, handles bus faults and starts without a jump, and migrate old ones to current APIs. Use when a robot jerks on controller activation, when read or write overruns the update rate, when hardware ends in the finalized state after a fault, or when export_state_interfaces code stops compiling. Not for controller gains; see tune-pid-controllers.
license: MIT
metadata:
  subcategory: control
  technologies: ros2_control, ros2, c++
  stage: implement
  level: senior
  environment: linux
  tools: ros2 control, controller_manager
  outputs: hardware plugin, ros2_control URDF tag, fault tests
  related: tune-pid-controllers, implement-can-bus-communication, write-ros-2-lifecycle-and-launch, simulate-robots-in-gazebo
  version: '1.0'
  provenance: original
---

# Write ros2_control hardware interfaces

End state: activating is motionless, losing the bus stops the machine, and the control loop never waits on I/O without a bound.

## Discover

- Installed version: `ros2 pkg xml hardware_interface -t version`. The API differs between Humble, Jazzy and Lyrical.
- What the drive does by itself when commands stop. If it has no watchdog, solve that first; a Linux process cannot be the only thing that stops a motor.
- Bus timing: bits per cycle over all joints, against the period you want.

## Workflow

1. **Declare interfaces in the `<ros2_control>` tag** and let the framework create them. On Jazzy and later you no longer return vectors from `export_state_interfaces`; you write through names:

   ```cpp
   hardware_interface::return_type ArmHw::read(
     const rclcpp::Time &, const rclcpp::Duration &)
   {
     if (!bus_.latest(frame_)) {               // non-blocking, preallocated
       return ++missed_ > max_missed_ ? hardware_interface::return_type::ERROR
                                      : hardware_interface::return_type::OK;
     }
     missed_ = 0;
     for (std::size_t i = 0; i < pos_names_.size(); ++i) {
       set_state(pos_names_[i], frame_.position[i]);
     }
     return hardware_interface::return_type::OK;
   }
   ```

   Build the name strings once in `on_configure`, not in the loop.
2. **Split the lifecycle.** `on_configure` opens the bus and reads state. `on_activate` copies measured position into the command interfaces, checks that they are finite, then enables the drive. `on_deactivate` stops motion, then disables.
3. **Guard `write()`.** While the component is inactive, the framework may still call `write()`, and whether commands go out is left to you. Return early unless enabled, and reject NaN.
4. **Implement `on_error` as real recovery.** After `ERROR` from `read` or `write`, returning success takes the component to unconfigured, from where it can be brought back. Any other result finalises it, and only a restart of the controller manager helps.
5. **Test without a robot**: the same URDF with `mock_components/GenericSystem`, then your plugin against a virtual bus such as `vcan`.
6. **First powered activation**: joints unloaded or supported, drive current limit low, hardware stop checked with the controller manager running, and only `joint_state_broadcaster` active. Move by hand and check signs and units before starting any controller that commands.

## Real-time rules

- No allocation, locks held by other threads, file or console output in `read` and `write`. Serial and TCP devices get their own thread with a lock-free exchange, or an asynchronous component.
- The default update rate is 100 Hz. The loop thread asks for FIFO priority 50, which needs `rtprio` and `memlock` limits for the user; otherwise it warns and runs at normal priority.
- `return_type::ERROR` for one lost frame stops the whole robot. Count consecutive misses, and derive the threshold from the distance covered in that time.

## Pitfalls

- **Zero-initialised commands are the classic jump.** A position command of 0.0 at activation sends the joint to zero at full speed.
- **Joint limits are enforced by default on current versions.** Values in the URDF that were ignored on Humble now clamp motion.
- **Chainable controllers changed on Lyrical**: `on_export_reference_interfaces()` became `on_export_reference_interfaces_list()`, returning shared pointers. An old method without `override` compiles and is never called.
- **`controller_manager` remappings no longer reach controllers** on Lyrical. Pass them through the spawner with `--controller-ros-args`.
- **Encoder zero after power loss.** Refuse to activate if the absolute position is not valid, instead of assuming home.

## Verify

- `ros2 control list_hardware_components` shows active, and `list_hardware_interfaces` shows each one available and claimed as intended.
- Record 1 kHz encoder data during twenty activations; movement stays within encoder noise.
- Pull the bus cable at low speed: the drive stops through its own timeout, the component reports the fault, and replugging plus reconfiguring recovers it.
- Periodicity on the controller manager's `/diagnostics` stays within limits for an hour with full CPU load from `stress-ng`.

## References

- [Writing a hardware component](https://control.ros.org/rolling/doc/ros2_control/hardware_interface/doc/writing_new_hardware_component.html)
- [Handling errors in read and write](https://control.ros.org/rolling/doc/ros2_control/hardware_interface/doc/handling_errors_during_read_write.html)
- [Controller manager, determinism and parameters](https://control.ros.org/rolling/doc/ros2_control/controller_manager/doc/userdoc.html)
