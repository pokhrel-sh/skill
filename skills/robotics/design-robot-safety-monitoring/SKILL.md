---
name: design-robot-safety-monitoring
description: Design the safety architecture of a robot, separating certified functions from software monitoring, with stop categories, watchdog chains and fault reactions. Use when an emergency stop goes through ROS, when a hung process leaves motors running, when planning human access to a robot cell, or when a hazard analysis asks how each fault is detected. Not a replacement for a formal risk assessment.
license: MIT
metadata:
  subcategory: systems
  technologies: any, ros2, plc
  stage: design
  level: staff
  environment: any
  tools: risk assessment, fault injection
  outputs: hazard table, stop-function specification, fault-injection report
  related: use-watchdogs-effectively, engineer-to-iso-26262-safety, avoid-dynamic-obstacles, write-ros2-control-hardware-interfaces
  version: '1.0'
  provenance: original
---

# Design robot safety monitoring

End state: every hazard has a protective function that works when the main computer is hung, and software monitoring adds early warning without being counted as protection.

## Workflow

1. **Assess risk before choosing parts.** For each hazard, record severity, exposure and possibility of avoidance, and derive the required performance level under ISO 13849-1:2023. A qualified person must sign this. In the EU the machinery legislation applies, and in the US the ANSI/A3 R15.06 family and OSHA rules; confirm which editions bind you.
2. **Find the application standard**: ISO 10218-1 and -2 (2025) for industrial arms, now including the collaborative guidance from ISO/TS 15066, and ISO 3691-4 for driverless trucks. Check the publisher's page for the current edition, since a revision of 3691-4:2023 is in progress.
3. **Draw two layers and keep them apart.**

   | | Safety-rated layer | Monitoring layer |
   |---|---|---|
   | Runs on | Safety relay or PLC, certified scanner, drive with STO or SS1 | ROS nodes on Linux |
   | Does | Emergency stop, protective stop, speed and field supervision | Health, plausibility, slow-down, diagnostics |
   | If it dies | Fails to the safe state by design | The safety layer still stops the robot |
   | Counts towards risk reduction | Yes | No |

4. **Specify each stop.** Category 0 removes power at once. Category 1 brakes under control and then removes power. Category 2 stops with power kept. Choose per hazard: cutting power on a balancing robot, a loaded lift or a fast vehicle can be the worse outcome. Emergency stops need category 0 or 1.
5. **Build a watchdog chain in which each link checks the one above**: application heartbeat, driver node, motor controller command timeout, safety controller. Set each time from distance: speed times total detection plus braking time must fit within the clearance.
6. **Define reset.** Releasing the button must not restart motion. Restart needs a separate deliberate action from a position with a view of the danger zone.
7. **Inject the faults** in the table below, at low speed in an empty fenced area, after confirming that the hardware stop works by itself.

## Faults to inject

| Fault | Expected reaction |
|---|---|
| Kill, then *freeze* (`SIGSTOP`) the controller | Drive timeout stops motion |
| Fill the CPU and the disk | Deadline monitor degrades, then stops |
| Unplug the scanner; repeat its last frame | Protective stop; staleness detected by content and not only by arrival |
| Encoder jump or stuck value | Plausibility check against model or second sensor |
| Break one of two emergency stop channels | Discrepancy detected, restart refused |

## Pitfalls

- **A frozen process still holds its sockets open**, so liveliness by connection or process ID reports it healthy. Heartbeats must come from the loop doing the work, not from a separate timer thread.
- **ROS 2 QoS deadline and liveliness are useful diagnostics** and nothing more. Neither the middleware nor Nav2's collision monitor is certified.
- **Wireless emergency stops** need a device designed for that, which stops on loss of link. A phone application is not one.
- **Braking distance measured empty** is wrong at full load, on a ramp or with worn wheels. Take the worst case.
- **Muting scanner fields for docking** is the classic hidden hole. Tie the mute to position checked by a safety-rated signal and limit its duration.
- **Alarms that fire daily get bypassed.** Track nuisance stops as defects.

## Verify

- Every row of the hazard table links to a function, a required level, evidence for the achieved level and a test record.
- Measured stop time and distance at maximum speed and load, 10 repetitions, with the worst value used for field sizing.
- Unplug the main computer while the robot moves slowly; it stops within specification.
- Re-run the injection list after any change to firmware, speed limits, payload or layout, and record who approved the result.

## References

- [ISO 13849-1:2023, safety-related parts of control systems](https://www.iso.org/standard/73481.html)
- [ISO 13850:2015, emergency stop function](https://www.iso.org/standard/59970.html)
- [ISO 10218-2:2025, robot applications and cells](https://www.iso.org/standard/73934.html)
- [Nav2 collision monitor and its limits](https://docs.nav2.org/rolling/configuration_and_development/configuration_guide/core_servers/collision_monitor/configuring_collision_monitor_node/)
