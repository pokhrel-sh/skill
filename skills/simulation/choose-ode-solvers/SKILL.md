---
name: choose-ode-solvers
description: Choose and configure an ODE integrator from stiffness, accuracy, events and conservation needs, and prove the answer is converged. Use when solve_ivp crawls or takes hundreds of thousands of evaluations, a dose or pulse has no effect, tolerances are left at defaults, chemistry or circuit models blow up, or event times are missed. Not for long energy-conserving orbits, see use-symplectic-integrators.
license: MIT
metadata:
  subcategory: numerics
  technologies: python, scipy, julia, sundials
  stage: design
  level: mid
  environment: any
  tools: scipy
  outputs: solver choice with reason, tolerance study, event handling
  related: use-symplectic-integrators, ensure-numerical-stability, build-system-dynamics-models, calibrate-simulation-parameters, model-robot-dynamics
  version: '1.0'
  provenance: original
---

# Choose ODE solvers

End state: a method matched to the problem, tolerances that came from a convergence check, and discontinuities the solver was told about.

## Workflow

1. **Integrate a short span with an explicit method and an implicit one, and compare evaluation counts.** That is the cheapest stiffness test. On the Robertson kinetics problem to `t = 40` with `rtol=1e-6`, SciPy's `RK45` needs about 242,000 right-hand-side calls and `BDF` about 450, for the same answer.
2. **Pick the family:**

   | Condition | SciPy | Elsewhere |
   |---|---|---|
   | Non-stiff, loose to moderate accuracy | `RK45` | `Tsit5()` in Julia |
   | Non-stiff, `rtol` below about 1e-8 | `DOP853` | `Vern7()`, `Vern9()` for the tightest |
   | Stiff, tight accuracy, modest size | `Radau` | `Rodas5P()`, `RadauIIA5()` |
   | Stiff, large system | `BDF` with sparsity | CVODE BDF with a Krylov solver |
   | Unknown or changing stiffness | `LSODA` | Automatic switching algorithm |
   | Hamiltonian, very long time | Do not use these | Symplectic, see `use-symplectic-integrators` |

3. **Set both tolerances.** `solve_ivp` defaults to `rtol=1e-3, atol=1e-6`. `atol` is in state units: a species living near 1e-9 is entirely uncontrolled by the default. Pass an array with one `atol` per component, roughly the size below which you do not care.
4. **Tell the solver about discontinuities.** Stop and restart at each dose, switch or impact time. Restarting is exact and usually cheaper than a small `max_step`.
5. **Give stiff solvers a Jacobian**, or at least `jac_sparsity`. Otherwise finite differences cost one evaluation per state for each refresh.
6. **Converge it:** tighten both tolerances tenfold and compare the quantity you report, not the whole curve.

## Pitfalls

- **Skipped pulses.** Where the solution is flat the step grows without limit and jumps over a brief input. For `y' = -y + 100` active only on 50 to 50.5, default `solve_ivp` over 0 to 100 returns exactly zero with `success=True`; `max_step=0.25` finds a peak near 38.
- **`t_eval` does not control accuracy.** Output points are interpolated from whatever steps were taken. Asking for more points gives a smoother picture of the same error.
- **Event functions are checked for sign changes between steps.** Two crossings within one step cancel out and vanish. Touching zero without crossing is not detected at all.
- **Clamping negative concentrations inside the right-hand side** makes it non-smooth and collapses the step. Tighten `atol`, or integrate the logarithm.
- **"Step size becomes too small"** more often means a real singularity, a sign error or an infinity in the model than a solver problem. Plot the last accepted states first.
- **Tolerance is local.** Error per step is controlled, not global error, so a chaotic or unstable system can be far off at the end with every step accepted.

## Verify

- Linear decay `y' = -k y` and a stiff linear pair with eigenvalues -1 and -1000 against their exponentials.
- Harmonic oscillator: `y² + v²` is constant. SciPy's default `RK45` loses about 2% of it by `t = 1000`, a quick demonstration of why defaults are not for long runs.
- Conserved totals (mass in a closed reaction network) hold to rounding even in a wrong solution, because Runge-Kutta and BDF preserve linear invariants. Do not use them as the accuracy check.
- With a fixed-step method of order `p`, halving the step divides the error by about `2**p`. A lower observed order points to a discontinuity.

## References

- [SciPy solve_ivp](https://docs.scipy.org/doc/scipy/reference/generated/scipy.integrate.solve_ivp.html)
- [DifferentialEquations.jl ODE solver guide](https://docs.sciml.ai/DiffEqDocs/stable/solvers/ode_solve/)
- [SUNDIALS CVODE](https://sundials.readthedocs.io/en/latest/cvode/index.html)
