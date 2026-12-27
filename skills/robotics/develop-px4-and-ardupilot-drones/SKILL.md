---
name: develop-px4-and-ardupilot-drones
description: Develop companion-computer control for PX4 or ArduPilot multirotors, from SITL to first flight, with correct frames, offboard streaming and failsafes. Use when offboard mode is rejected or drops out, when ROS 2 receives nothing from /fmu topics, when the drone flies the wrong way, or when upgrading PX4 breaks parameters or messages. Covers authorised civil flying only.
license: MIT
metadata:
  subcategory: systems
  technologies: px4, ardupilot, mavlink, ros2, uxrce-dds
  stage: implement
  level: senior
  environment: linux, flight controller
  tools: qgroundcontrol, px4 sitl, sim_vehicle.py, mavsdk
  outputs: simulated mission, failsafe matrix, flight test plan
  related: simulate-robots-in-gazebo, implement-extended-kalman-filters, build-hardware-in-the-loop-rigs, configure-ros-2-qos-and-dds
  version: '1.0'
  provenance: original
---

# Develop PX4 and ArduPilot drones

End state: the mission passes in simulation with every link and sensor failure injected, and the aircraft gets home or lands without the companion computer.

## Decisions

| Need | Choice |
|---|---|
| Custom estimators or controllers inside the autopilot, ROS 2 close to its internals | PX4 |
| Broad vehicle types, long field history, Lua scripts on board | ArduPilot |
| Waypoints and simple commands from a companion | MAVSDK or MAVLink guided commands, no ROS needed |
| Own flight behaviour in ROS 2 on PX4 | PX4 ROS 2 Interface Library, which its documentation calls a safer alternative to raw offboard |

## Workflow

1. **Start in simulation.** `make px4_sitl gz_x500`, or `sim_vehicle.py -v ArduCopter --console --map`. Keep the firmware version identical to the aircraft's.
2. **Connect ROS 2 to PX4**: `MicroXRCEAgent udp4 -p 8888`, with `px4_msgs` taken from the branch or tag that matches the firmware. Subscribe with sensor-data QoS. The default reliable subscription is incompatible with PX4 publishers and receives nothing.
3. **Convert frames in one place.** PX4 uses NED for world and FRD for body; ROS uses ENU and FLU. ENU to NED swaps x and y and negates z, so a climb to 5 m is `z = -5`. Test with a pure north, then a pure up setpoint.
4. **Stream before switching.** PX4 needs a running stream of `OffboardControlMode`, or MAVLink setpoints, before it accepts offboard mode or arming in it. Send at 10 Hz or more for at least a second first. It drops out when the stream stops for longer than `COM_OF_LOSS_T`, 1.0 s by default.
5. **Set failure behaviour explicitly.** `COM_OBL_RC_ACT` defaults to position mode, which expects a pilot. For autonomous work choose hold, return or land. In ArduPilot, `GUID_TIMEOUT` is 3 s for velocity and attitude targets, after which the copter stops.
6. **Bench test with propellers removed**: mode changes, arming logic, and the kill and mode switches of the radio.
7. **First flight**: legal requirements met, a geofence, open area, safety pilot with a radio link that can take over in one switch, and return altitude above obstacles. Let the pilot take off and hover manually, engage external control at a safe height, and command one small displacement.

## Upgrade traps in PX4 1.18

- Stick override is now based on stick *speed* (`MAN_OVERRIDE_SPD`) in place of `COM_RC_OVERRIDE` and `COM_RC_STICK_OV`. Practise the takeover again.
- `EKF2_EN_BOOT` became `EKF2_SENS_EN`, and GPS offsets and delay moved to `SENS_GPS0_*` and `SENS_GPS1_*`.
- Several commander parameters were removed, so an old parameter file loads only in part. Compare after loading.
- Messages are versioned since 1.16. If firmware and `px4_msgs` differ, run the message translation node.

## Pitfalls

- **ROS 2 setpoints are not supervised, only the heartbeat is.** If your planner hangs while another thread keeps sending `OffboardControlMode`, PX4 continues on the last setpoint. Generate both from the same loop.
- **Setpoints published in other modes collide with the internal controllers**, because PX4 cannot tell them apart.
- **Vision pose with the wrong delay or covariance** makes a slow, growing circular motion ("toilet bowl"). Bad compass data looks identical; check both.
- **Vibration ruins the estimator before it looks bad on video.** Inspect the accelerometer spectrum and clipping counters in the log after the first hover.
- **Low battery reduces thrust margin**, so gains tuned at full charge may saturate at the end of the flight.

## Verify

- In SITL, script the loss of companion, radio, GPS and battery at each mission phase; the resulting mode matches the failsafe matrix each time.
- Replay a flight log beside the simulated one and compare tracking error and estimator innovations.
- Kill the companion process in a manual-ready hover at a safe height: the aircraft holds or lands as configured, and the pilot regains control at once.
- The flight log is reviewed after every flight, before the next take-off.

## References

- [PX4 offboard mode](https://docs.px4.io/main/en/flight_modes/offboard)
- [PX4 ROS 2 user guide](https://docs.px4.io/main/en/ros2/user_guide)
- [PX4 1.18 release notes and upgrade guide](https://docs.px4.io/main/en/releases/1.18)
- [ArduPilot guided mode commands](https://ardupilot.org/dev/docs/copter-commands-in-guided-mode.html)
