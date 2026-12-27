---
name: design-lqr-and-mpc-controllers
description: Design LQR and model predictive controllers with correct discretisation, weights, offset-free tracking and solver deadlines. Use when an LQR works in simulation and oscillates on hardware, when MPC goes infeasible or misses its deadline, when there is steady-state error under load, or when deciding if MPC is worth it over PID. Not for single-loop tuning; see tune-pid-controllers.
license: MIT
metadata:
  subcategory: control
  technologies: python, c++, osqp, acados, casadi
  stage: design
  level: senior
  environment: any
  tools: scipy, osqp, acados
  outputs: controller design, gain or QP formulation, timing report
  related: tune-pid-controllers, model-robot-dynamics, choose-optimization-algorithms, generate-smooth-trajectories
  version: '1.0'
  provenance: original
---

# Design LQR and MPC controllers

End state: a controller whose model includes the real delay, whose weights trace to physical limits, and which has a defined action when the solver fails.

## Decisions

| Situation | Controller |
|---|---|
| One input, one output, no important limits | PID with feedforward |
| Coupled states, operation far from limits | LQR, with gain scheduling across operating points |
| Limits are active in normal use (steering angle, slip, workspace) | Linear MPC, solved as a QP |
| Large angles, contact or obstacle constraints | Nonlinear MPC with real-time iteration |
| Loop above 1 kHz on a small processor | LQR, or explicit MPC with few states |

## Workflow

1. **Write the model with the delay in it.** Add one state per delayed input sample. A delay of one or two periods between sensing and torque is the usual reason a perfect simulation shakes on the robot.
2. **Discretise exactly at the control period** and solve the *discrete* Riccati equation. A continuous-time gain at 50 Hz can be unstable.

   ```python
   import numpy as np
   from scipy.linalg import solve_discrete_are
   from scipy.signal import cont2discrete

   def dlqr(A, B, Q, R, dt):
       n = A.shape[0]
       Ad, Bd, *_ = cont2discrete((A, B, np.eye(n), np.zeros_like(B)), dt)
       P = solve_discrete_are(Ad, Bd, Q, R)
       K = np.linalg.solve(R + Bd.T @ P @ Bd, Bd.T @ P @ Ad)
       assert np.max(np.abs(np.linalg.eigvals(Ad - Bd @ K))) < 1
       return Ad, Bd, K, P
   ```

3. **Choose weights by Bryson's rule**: each diagonal entry is 1 over the square of the largest acceptable value for that state or input. Then adjust one ratio at a time.
4. **Track with feedforward**: `u = u_ref - K @ (x - x_ref)`, where the reference satisfies the dynamics. Regulating to a point that is no equilibrium produces permanent error.
5. **Remove offset** by estimating a constant disturbance in the observer and shifting the target. Integral states also work, but they need anti-windup.
6. **Build the MPC on top of the LQR.** Use its `P` as terminal cost, so that with no active constraint the two give the same input. That is also the best unit test for the QP.
7. **Keep the QP feasible.** Input limits stay hard. State limits get slack variables with a large linear penalty plus a small quadratic one; a quadratic penalty alone always allows some violation.
8. **Guarantee the deadline.** Warm start by shifting the previous solution, cap the iterations, and use the result of time `k` at `k + 1`, with the state predicted forward to match.

## When the solver does not return a solution

Decide the order before the first hardware run: apply the next input from the last good plan for a limited number of periods, then hand over to a simple stopping controller, then trigger the drive's safe stop. Prove that chain on a stand, with the robot supported and power limited, before the robot carries its own weight.

## Pitfalls

- **Solvers return numbers even when they fail.** Check the status every cycle: OSQP can report `solved inaccurate` or `primal infeasible` and still leave values in the result vector.
- **A horizon shorter than the braking time** drives to a wall at full speed and becomes infeasible there.
- **States in mixed units condition the problem badly**, and first-order solvers then need many times more iterations. Scale to order one.
- **LQR margins hold for full-state feedback only.** With an observer they can disappear; verify the loop at the plant input.
- **Linearising about a moving reference and forgetting the affine term** gives drift that looks like a bad weight.
- **High weights on position with a noisy estimate** turn noise into torque. Shape with an input-rate cost.

## Verify

- With constraints inactive, MPC and LQR inputs agree to solver tolerance on random states.
- Monte Carlo in simulation: mass, friction and delay each varied over their plausible ranges; report the fraction that stays stable.
- Measure solve time on the target computer under full system load. The 99.9th percentile stays under the budget, and the overrun path is exercised by an artificial delay.
- On hardware, apply small disturbances first, and compare predicted with measured state one step and ten steps ahead.

## References

- [Underactuated Robotics, linear quadratic regulators](https://underactuated.mit.edu/lqr.html)
- [OSQP documentation](https://osqp.org/docs/)
- [acados documentation](https://docs.acados.org)
