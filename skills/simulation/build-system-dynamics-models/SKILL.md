---
name: build-system-dynamics-models
description: Build stock-and-flow models with consistent units, a justified time step and delays of the right shape. Use when a stock goes negative, results oscillate or change when TIME STEP is halved, a Vensim model gives different numbers in Python through PySD, or a policy model needs credible feedback structure. Not for models with individual agents, see build-agent-based-models.
license: MIT
metadata:
  subcategory: models
  technologies: python, vensim, stella, pysd
  stage: design
  level: mid
  environment: any
  tools: vensim, pysd
  outputs: stock-flow diagram, equations with units, time-step test, extreme-condition tests
  related: choose-ode-solvers, calibrate-simulation-parameters, simulate-epidemics, build-agent-based-models
  version: '1.0'
  provenance: original
---

# Build system dynamics models

End state: every equation balances in units, stocks change only through flows, behaviour is unchanged when the step is halved, and extreme inputs give sane outputs.

## Workflow

1. **Draw the reference mode first**: the real time series, or a sketch, of the behaviour to explain. It sets the horizon and which loops belong. Without it the model grows until nobody can falsify it.
2. **Classify each variable.** Freeze time: whatever still has a value is a stock. Rates such as sales per week are flows, even if the business reports them as levels.
3. **Write units on every constant**, then run the tool's unit check. A constant with the unexplained unit `1/week`, or a "fudge factor" of 1, usually hides a missing time constant.
4. **Make each outflow depend on its stock.** `shipments = min(desired, inventory / min_ship_time)` cannot drain below zero. A nonnegative-stock checkbox or `MAX(0, ...)` on the *stock* silently creates material; put the limit on the flow.
5. **Choose delay order from evidence**, not from the default:

   | Delay | Response to a pulse | Fits |
   |---|---|---|
   | First order | Peak outflow immediately, long tail | Well-mixed pools, attrition |
   | Third order | Rise, peak, decay | Supply lines, construction, hiring |
   | Pipeline (fixed) | Pulse emerges intact | Conveyor, fixed contract term |

   Material delays conserve quantity; information delays (smoothing) do not. Swapping one for the other breaks mass balance without an error.
6. **Set the step** to at most a quarter of the shortest time constant, remembering that a third-order delay of length `D` contains three stages of `D/3`. Use a power of two such as 0.125: adding 0.1 a hundred times gives 9.99999999999998, so events tested with `=` never fire.
7. **Test by halving the step.** If the trajectory moves visibly, halve again.

## Pitfalls

- **Euler against RK4 disagree at switches.** Pulses, `IF THEN ELSE` and integer logic are evaluated at intermediate stages by RK4, so a one-step pulse is averaged. Use Euler with a small step for models full of discrete logic, RK4 for smooth oscillators, where Euler injects energy and amplifies the swing.
- **PySD integrates with Euler** at the model's `TIME STEP`, whatever method the original model selected. Compare against the source tool with Euler set there, then judge the step.
- **Oscillation as a finding.** Damped wiggles with a period of about two steps are numerical. Real ones keep their period when the step halves.
- **Initial transients.** Starting away from equilibrium makes the first policy result a mix of policy and settling. Initialise stocks algebraically from the balanced flows, and apply the shock later.
- **Exogenous time series doing the work.** If the behaviour vanishes when inputs are flat, the loops explain nothing.

## Verify

- Single stock with outflow `S / tau`: the result follows `S0 * exp(-t / tau)`, with half-life `0.693 * tau`. Euler at `dt = tau / 4` is visibly low, which calibrates your eye.
- Logistic growth reaches half its capacity at the time given by the closed form.
- Material balance: initial stock plus cumulative inflow minus cumulative outflow equals the current stock, summed over the whole chain including delays.
- Extreme conditions: zero demand gives zero shipments, no workers gives no output, infinite price gives no sales. Automate these as tests.
- An equilibrium start with no shock gives flat lines to rounding.

## References

- [PySD documentation](https://pysd.readthedocs.io/en/master/)
- [PySD source and releases](https://github.com/SDXorg/pysd)
