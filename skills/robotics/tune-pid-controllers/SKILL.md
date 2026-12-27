---
name: tune-pid-controllers
description: Tune PID loops for motors, joints and vehicle motion with feedforward, anti-windup, filtered derivative and correct loop ordering. Use when a joint oscillates, overshoots after a long saturation, buzzes at standstill, has steady-state error, or when gains stopped working after changing the loop rate. Not for multivariable or constrained control; see design-lqr-and-mpc-controllers.
license: MIT
metadata:
  subcategory: control
  technologies: python, c, ros2_control
  stage: optimize
  level: mid
  environment: any
  tools: oscilloscope or logger, python
  outputs: tuned gains, step and disturbance responses, controller code
  related: design-lqr-and-mpc-controllers, write-ros2-control-hardware-interfaces, generate-smooth-trajectories, model-robot-dynamics
  version: '1.0'
  provenance: original
---

# Tune PID controllers

End state: gains chosen from recorded step and load responses, with written stability margins, in code that behaves during saturation and mode changes.

## Before moving anything

Set the drive's own current and speed limits low, arrange travel so that hitting an end stop is harmless, and prove that the stop button removes torque while the loop is running. An unstable loop reaches full output within a few samples, so software limits in the same controller are not protection.

## Workflow

1. **Log at the loop rate**: setpoint, measurement, output before and after saturation, and actual period. Most "tuning" problems are visible there as delay, jitter or clipping.
2. **Verify the sign open loop.** A small positive output must raise the measurement.
3. **Tune from the inside out.** Current, then velocity, then position, each 5 to 10 times slower than the loop it wraps. Tuning position over a sluggish velocity loop cannot succeed.
4. **Add feedforward before feedback gain.** Velocity, acceleration, gravity and friction terms do the predictable work, and leave feedback with small errors.
5. **Raise P** until the response is quick with slight overshoot, then back off by about 40 percent. Add D only if damping is missing, and I last, with an integral time several times the closed-loop rise time.
6. **Use a sound implementation**:

   ```python
   class Pid:
       def __init__(self, kp, ki, kd, tf, u_min, u_max):
           self.kp, self.ki, self.kd, self.tf = kp, ki, kd, tf
           self.u_min, self.u_max = u_min, u_max
           self.i = self.d = 0.0
           self.y = None

       def reset(self, y, u, r):
           self.y, self.d = y, 0.0
           self.i = u - self.kp * (r - y)

       def step(self, r, y, dt, ff=0.0):
           if self.y is None:
               self.reset(y, 0.0, r)
           self.d += dt / (self.tf + dt) * ((y - self.y) / dt - self.d)
           self.y = y
           e = r - y
           raw = self.kp * e + self.i - self.kd * self.d + ff
           u = min(max(raw, self.u_min), self.u_max)
           if raw == u or (raw - u) * e < 0:
               self.i += self.ki * e * dt
           return u
   ```

   The derivative acts on the measurement, so a setpoint step causes no kick. Integration stops only when it would push further into saturation. `reset` gives a bumpless transfer from manual output.

## Reading the response

| Seen | Likely cause |
|---|---|
| Buzz at standstill | Derivative of quantised encoder counts. Speed resolution is `2*pi / (counts * dt)`; filter, or measure time between edges |
| Slow limit cycle around the target | Integral working against static friction; add a dead zone on the integrator |
| Overshoot only after large moves | Windup, or a setpoint faster than the actuator can follow |
| Stable with no load, oscillates with load, or the reverse | Inertia ratio changed; schedule gains or tune at the worst case |
| Oscillates at one frequency whatever the gain | Structural resonance; use a notch, not less P |

## Pitfalls

- **Gains that embed the sample period change when the rate does.** Check whether the library's `Ki` is per second or per sample before copying numbers.
- **Ziegler-Nichols aims for quarter-amplitude decay**, which is far too lively for a robot joint. Use it for a rough start at best.
- **Clamping output downstream, in the driver, defeats anti-windup** because the controller does not know that it saturated.
- **Pure delay limits bandwidth.** A total delay `T` costs `w * T` radians of phase at crossover `w`: 19 degrees at `1 / (3 * T)`, 57 degrees at `1 / T`. No gain set buys that back.
- **In `joint_trajectory_controller`, the PID runs only for velocity or effort command interfaces.** Gains set on a position interface do nothing.

## Verify

- Step, ramp and load-disturbance responses, small and large, saved with the gains that produced them.
- Double the gain in the inner and outer loop separately at low power limits; the system remains stable (6 dB of margin).
- Saturate for five seconds by blocking the output safely, then release; overshoot matches the unsaturated case.
- Repeat with minimum and maximum payload, cold and warm, at both ends of travel.

## References

- [Feedback Systems, Åström and Murray](https://www.cds.caltech.edu/~murray/books/AM08/pdf/fbs-public_24Jul2020.pdf)
- [ros2_controllers PID controller](https://control.ros.org/rolling/doc/ros2_controllers/pid_controller/doc/userdoc.html)
- [Joint trajectory controller](https://control.ros.org/rolling/doc/ros2_controllers/joint_trajectory_controller/doc/userdoc.html)
