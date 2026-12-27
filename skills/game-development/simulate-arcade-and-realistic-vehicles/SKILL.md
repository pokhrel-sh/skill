---
name: simulate-arcade-and-realistic-vehicles
description: Build drivable vehicles, from a forgiving arcade controller to raycast suspension with tyre slip, anti-roll and drivetrain. Use when a car flips in corners, bounces or sinks on its springs, slides like ice, jitters when parked, cannot drift predictably, or a Unity WheelCollider setup feels wrong. Not for modelling the car mesh; see model-realistic-vehicles.
license: MIT
metadata:
  subcategory: physics
  technologies: any, unity, unreal engine
  stage: implement
  level: senior
  environment: any
  tools: telemetry overlay
  outputs: vehicle controller, tuned suspension and tyre parameters, telemetry graphs
  related: stabilize-game-physics, implement-game-camera-systems, implement-fixed-timestep-loops, model-realistic-vehicles, choose-ode-solvers
  version: '1.0'
  provenance: original
---

# Simulate arcade and realistic vehicles

End state: the handling matches a written target ("60 to 0 in 3 s, drifts on handbrake, never rolls on tarmac"), telemetry explains every behaviour, and the parked car is motionless.

## Decisions

| Model | Choose when | Core idea |
|---|---|---|
| Velocity steering | Kart, mobile, crowds of AI cars | Decompose velocity into forward and sideways, and remove a set fraction of the sideways part each second; tilt the body only visually |
| Raycast wheels | Most action and open-world driving | Spring-damper per wheel plus a slip-based friction curve |
| Full drivetrain and tyre model | Simulation racing | Combined-slip tyres, load sensitivity, differential, substeps of 1 ms or less |

Begin one level simpler than you think. Players judge control, not accuracy.

## Workflow

1. **Set the mass and centre of gravity first.** Real mass, and centre at about axle height for a forgiving car. This cures more rollovers than any tyre setting.
2. **Derive the suspension from frequency**, not trial and error. Per wheel, with `m` the share of mass it carries:

   ```python
   import math

   def suspension(m, freq_hz, zeta):
       k = m * (2 * math.pi * freq_hz) ** 2
       c = 2 * zeta * math.sqrt(k * m)
       sag = m * 9.81 / k
       return k, c, sag

   print(suspension(375.0, 1.5, 0.5))   # about 33310 N/m, 3534 N s/m, 0.11 m
   ```

   Road cars sit near 1 to 1.5 Hz and race cars at 2 to 3 Hz or more. Rest length must exceed the sag plus bump travel.
3. **Apply spring force along the contact normal** and clamp it at zero, because a suspension cannot pull the car down.
4. **Calculate tyre force in the contact frame.** Lateral from slip angle, longitudinal from slip ratio, each rising to a peak then falling. Then limit the vector to `mu * load`: braking uses up cornering grip.
5. **Apply forces at the contact point**, then raise lateral application towards the centre of gravity if the car rolls too readily.
6. **Add assists openly**: speed-sensitive steering lock, anti-roll bars, yaw damping, downforce, in-air stabilisation. Give each its own number.
7. **Plot it live**: load, slip angle and force per wheel. Tuning by feel alone goes in circles.

## Pitfalls

- **Slip ratio divides by speed.** Near zero it becomes infinite and the parked car shudders. Below about 1 m/s, switch to a static-friction constraint or a velocity-clamping force.
- **Wheel spin is numerically stiff.** Light wheels with strong tyres oscillate at 60 Hz. Substep the wheels; in Unity use `WheelCollider.ConfigureVehicleSubsteps`, called once per vehicle.
- **One ray per wheel** drops into gaps and snaps up kerbs. Sweep a sphere or cylinder, or average several rays.
- **Grip lowered to enable drifting** makes the car understeer everywhere. Reduce *rear* grip on the handbrake and add yaw control instead.
- **Steering angle applied instantly** from a digital key saturates the front tyres. Ramp it and limit by speed.
- **Collisions at speed** convert into spin. Cap angular velocity from impacts and keep the hull collider smooth underneath.
- **Tuning on a flat plane.** Test on kerbs, crests, slopes and jumps from the first day.

## Verify

- Park on flat ground and on a 15-degree slope for 60 s with brakes on; drift is below 1 cm.
- Scripted runs of 0 to 100, 100 to 0, constant-radius circle and slalom, compared with the written targets, at 30 and 120 Hz physics.
- At rest, the four wheel loads sum to weight. If not, forces are being applied twice or clamped.
- Drop the car from 2 m: it settles in one or two oscillations.
- Let several people drive for five minutes with keyboard and gamepad, watching where they fight the car. Review chase-camera footage for wheel clipping and hovering.

## References

- [Car Physics for Games (Marco Monster, mirror)](https://asawicki.info/Mirror/Car%20Physics%20for%20Games/Car%20Physics%20for%20Games.html)
- [PhysX vehicles](https://nvidia-omniverse.github.io/PhysX/physx/5.4.1/docs/Vehicles.html)
- [Unity ConfigureVehicleSubsteps](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/WheelCollider.ConfigureVehicleSubsteps.html)
