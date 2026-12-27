---
name: calibrate-simulation-parameters
description: Fit simulator parameters to data while checking that the data can identify them and that uncertainty is honest. Use when different starting points give different fits, a fit is perfect but predicts badly, least_squares stalls on an ODE model, parameters hit their bounds, the simulator is stochastic or slow, or MCMC chains will not mix. Not for ranking which inputs matter, see run-global-sensitivity-analysis.
license: MIT
metadata:
  subcategory: rigor
  technologies: python, scipy, emcee
  stage: optimize
  level: senior
  environment: any
  tools: scipy, emcee
  outputs: calibrated parameters with intervals, identifiability check, held-out prediction test
  related: run-global-sensitivity-analysis, quantify-simulation-uncertainty, choose-optimization-algorithms, choose-ode-solvers, verify-and-validate-simulations
  version: '1.0'
  provenance: original
---

# Calibrate simulation parameters

End state: parameters the data can support, with intervals that include their trade-offs, tested on data the fit never saw.

## Workflow

1. **Recover known parameters first.** Generate synthetic data with realistic noise and sampling times from chosen values, then fit it. If this fails, the real data cannot work either, and you have saved the week.
2. **Write the likelihood from the measurement process**: noise that scales with level, detection limits, counts, autocorrelated residuals. Plain least squares claims constant independent Gaussian noise.
3. **Fit in natural scales.** Take logs of positive rates, divide each residual by its standard deviation, and pass `least_squares` the residual *vector*, not its sum.
4. **Check identifiability** with profile likelihood: fix one parameter on a grid, refit the others, and plot the best objective. A flat profile means no information; a one-sided flat one means only a bound exists.
5. **Repair by design, not by wishful fitting**: fix a parameter from literature, reparameterise to the identifiable product or ratio, or measure another output.
6. **Choose the engine by cost and noise:**

   | Simulator | Method |
   |---|---|
   | Fast, smooth | Multistart `least_squares`, then MCMC |
   | Fast, differentiable, many parameters | Hamiltonian Monte Carlo |
   | Slow (minutes or more), few parameters | Gaussian-process emulator, history matching or Bayesian optimisation |
   | Stochastic, likelihood unavailable | Approximate Bayesian computation, synthetic likelihood or neural posterior estimation |

7. **Hold out** a condition or period, not random points from the same curve.

## Pitfalls

- **ODE tolerance noise breaks finite differences.** In a predator-prey recovery test with noise-free data, `solve_ivp` at `rtol=1e-3` made `least_squares` stop at slightly wrong parameters (1.106 instead of 1.1) after 34 evaluations, reporting success. At `rtol=1e-10` it hit the truth in 9. Tighten the solver before touching the optimiser.
- **Random simulators under a deterministic optimiser.** Fix the seed across evaluations to smooth the surface, then repeat with several seeds, because each has its own optimum.
- **Parameters absorbing model error.** Calibrated values of a physical constant far from laboratory values mean that the structure is wrong. Add a discrepancy term, or accept that the numbers are not physical.
- **Bounds that bind.** An estimate sitting on its bound turns interval formulas into nonsense. Find out what pushes it.
- **Intervals from the Jacobian** (`inv(J.T @ J) * s²`) are local. For banana-shaped trade-offs they are badly wrong; use profiles or a posterior.
- **Weighting by number of points.** A dense time series drowns ten precious steady-state values. Model its autocorrelation instead of inventing weights.
- **Judging chains by eye.** `emcee` raises an `AutocorrError` when the chain is under 50 autocorrelation times. Run longer; do not pass `quiet=True` to silence it.

## Verify

- **Linear model with Gaussian noise**: the posterior mean and covariance must equal the generalised least-squares formulas.
- **Coverage**: calibrate 100 synthetic datasets; 90% intervals should contain the truth in about 90. Simulation-based calibration does this for Bayesian fits, with uniform rank histograms as the pass criterion.
- Residuals against time, level and each input show no pattern, and their variance matches the assumed noise.
- Ten starts agree on the objective *and* the parameters. Same objective with different parameters is the signature of non-identifiability.
- Held-out error is comparable to the training error plus propagated parameter uncertainty.

## References

- [SciPy least_squares](https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.least_squares.html)
- [Talts et al., Simulation-based calibration](https://arxiv.org/abs/1804.06788)
- [emcee autocorrelation analysis](https://emcee.readthedocs.io/en/stable/tutorials/autocorr/)
