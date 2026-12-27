---
name: use-symplectic-integrators
description: Integrate orbits, molecular dynamics and other Hamiltonian systems with leapfrog, Verlet or Boris schemes so energy error stays bounded over millions of steps. Use when total energy drifts in an N-body or MD run, planets spiral in or out, RK4 loses energy slowly, an adaptive step ruined conservation, or charged particles heat up in a magnetic field. Not for stiff or dissipative systems, see choose-ode-solvers.
license: MIT
metadata:
  subcategory: numerics
  technologies: python, c++, any
  stage: implement
  level: senior
  environment: any
  tools: numpy
  outputs: integrator, step-size justification, energy and reversibility tests
  related: choose-ode-solvers, ensure-numerical-stability, verify-and-validate-simulations, build-rigid-body-solver
  version: '1.0'
  provenance: original
---

# Use symplectic integrators

End state: energy error that oscillates within a band set by the step size and does not trend, over a run as long as the science needs.

## Workflow

1. **Confirm the system qualifies.** It must be Hamiltonian, with no drag, thermostat or explicit damping. With dissipation there is nothing to conserve, and a general solver is usually the better choice.
2. **Use kick-drift-kick leapfrog** (velocity Verlet) for separable forces. It needs one force evaluation per step, because the last kick's force is reused:

   ```python
   def leapfrog(q, v, acc, h, steps):
       a = acc(q)
       for _ in range(steps):
           v = v + 0.5 * h * a
           q = q + h * v
           a = acc(q)
           v = v + 0.5 * h * a
       return q, v
   ```

3. **Set the step from the fastest motion.** Stability needs `h * omega_max < 2`; useful accuracy typically starts near 20 steps per shortest period. In molecular dynamics the bond to hydrogen is that period, which is why it is constrained when steps of about 2 fs are wanted.
4. **Keep the step constant**, or change it only by a scheme designed to be time-symmetric. See the first pitfall.
5. **Match the scheme to the force:**

   | Situation | Scheme |
   |---|---|
   | Position-dependent forces | Leapfrog |
   | Tight accuracy, smooth forces | Yoshida or Forest-Ruth fourth order, three force evaluations |
   | Magnetic field | Boris push: half electric kick, exact-magnitude rotation, half kick |
   | One dominant central mass | Wisdom-Holman splitting (Kepler drift plus perturbation kicks) |
   | Fast bonds, slow long-range forces | Multiple time stepping (r-RESPA), outer step kept clear of resonance |

6. **Monitor** energy, linear and angular momentum at synchronised times.

## Pitfalls

- **Naive adaptive steps destroy the benefit.** On an eccentric Kepler orbit (e = 0.5), choosing `h` from the current radius made leapfrog's relative energy error grow steadily: about 0.0001, 0.001 and 0.004 after 10, 100 and 400 orbits. The same scheme at 200 fixed steps per orbit stayed below 0.003 throughout.
- **RK4 looks better at first.** In that test its error was about 1e-5 after 10 orbits and forty times that after 400, still below leapfrog's band, for four times the force evaluations. Extrapolate the linear trend to your run length: here the lines cross near 3,000 orbits.
- **Half-step velocities in the energy.** Combining `v(t + h/2)` with `q(t)` gives a spurious first-order ripple. Synchronise before measuring.
- **Bounded energy does not mean correct positions.** Phase error still accumulates, so the ellipse slowly precesses. Do not claim a perihelion shift smaller than the numerical one.
- **Fourth-order compositions contain a negative substep**, so they cannot be used with friction, diffusion or anything irreversible, and the stability limit is tighter than leapfrog's.
- **Truncated potentials.** A force cut off without shifting the energy makes total energy jump whenever a pair crosses the cutoff. That resembles integrator failure.
- **Non-reproducible force sums** from threads give a random walk in energy. It grows like the square root of time and is unrelated to `h`.

## Verify

- **Order**: halving `h` divides the width of the energy band by 4 for leapfrog, by 16 for fourth order.
- **Reversibility**: integrate forward `N` steps, negate velocities, integrate `N` more. The start returns to rounding error, not merely to truncation error. A failure means the implementation is not symmetric.
- **Kepler two-body**: the period satisfies `T² = 4π²a³/(GM)`, and angular momentum is constant to rounding for a central force.
- **Harmonic oscillator** at `h * omega = 1.99` stays bounded; at 2.01 it diverges within a few hundred steps.
- **Boris in a uniform field**: speed is exactly constant and the gyroradius is `m v / (q B)` at small steps.

## References

- [Hairer, Lubich and Wanner on the Störmer-Verlet method](https://doi.org/10.1017/S0962492902000144)
- [DifferentialEquations.jl symplectic integrators](https://docs.sciml.ai/DiffEqDocs/stable/solvers/dynamical_solve/)
