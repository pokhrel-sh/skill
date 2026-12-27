---
name: run-global-sensitivity-analysis
description: Rank and apportion output variance across uncertain inputs with Morris screening and Sobol indices, with enough samples to trust the order. Use when one-at-a-time sweeps mislead, a model has too many parameters to calibrate, SALib returns negative, zero or unstable indices, or inputs are correlated. Not for propagating input spread to an output interval, see quantify-simulation-uncertainty.
license: MIT
metadata:
  subcategory: rigor
  technologies: python, salib, scipy
  stage: discover
  level: mid
  environment: any
  tools: salib, scipy
  outputs: input ranges with sources, screening plot, Sobol indices with intervals, factors to fix
  related: quantify-simulation-uncertainty, calibrate-simulation-parameters, build-monte-carlo-simulations, manage-random-streams-reproducibly
  version: '1.0'
  provenance: original
---

# Run global sensitivity analysis

End state: inputs split into "measure this better", "interacts, handle with care" and "fix at nominal", with the ranking stable under resampling.

## Workflow

1. **Set ranges with a source for each.** Indices describe the ranges as much as the model. A plus or minus 10% default for everything makes the best-known input look as important as the worst-known.
2. **Pick the output deliberately**: a scalar tied to the decision (peak, time to threshold, cost). For time series compute indices at chosen times, or on principal components.
3. **Screen first if there are more than about 15 inputs.** Morris costs `r * (D + 1)` runs, with `r` around 10 to 50. Plot `mu_star` against `sigma`: low on both means negligible; high `sigma` means nonlinearity or interaction. Use `mu_star` rather than `mu`, whose signs can cancel.
4. **Run Sobol on the survivors:**

   ```python
   import numpy as np
   from SALib.analyze import sobol as analyze
   from SALib.sample import sobol as sample
   from SALib.test_functions import Ishigami

   problem = {"num_vars": 3, "names": ["x1", "x2", "x3"], "bounds": [[-np.pi, np.pi]] * 3}
   X = sample.sample(problem, 1024, calc_second_order=False, seed=1)
   Y = Ishigami.evaluate(X)
   assert np.isfinite(Y).all()
   S = analyze.analyze(problem, Y, calc_second_order=False, seed=1)
   print(S["S1"], S["ST"], S["ST_conf"])
   ```

   Cost is `N * (D + 2)`, or `N * (2D + 2)` with second-order indices, which is the default. Keep `N` a power of two.
5. **Read both indices.** `S1` is the variance removed, on average, by learning that input: use it to prioritise measurement. `ST` near zero is the condition for fixing an input. A small `S1` alone is not.
6. **Double `N`** and check that the ranking and intervals hold.

## Pitfalls

- **Failed runs poison everything, silently.** With NaN in a few outputs, SALib returned `S1 = [0, 0]` rather than an error. Dropping those rows breaks the sample's paired structure. Fix the crash, shrink the range or impute, and say so.
- **Reordered results.** Outputs must return in the exact order of `X`. A parallel map that yields on completion scrambles the pairs, and all indices drift to noise.
- **Mismatched `calc_second_order`** between sampling and analysis raises an "Incorrect number of samples" error in most cases; keep the flag in one variable.
- **Negative first-order values** within their confidence interval are sampling noise. Do not clip them and call it converged.
- **Correlated inputs.** Classic Sobol indices assume independence; feeding dependent samples makes them uninterpretable. Group the correlated inputs, or use Shapley effects.
- **Stochastic simulators.** Seed noise becomes unexplained variance that inflates total indices. Average replicates per point, or add the seed as a declared input.
- **Variance is the wrong lens** for heavily skewed outputs or tail risks. Analyse the log, or use a moment-independent measure.

## Verify

- **Ishigami function** with a = 7, b = 0.1 has exact indices: first order 0.314, 0.442, 0; total 0.558, 0.442, 0.244. At `N = 1024` expect agreement within about 0.02, with half-widths up to about 0.08.
- **Linear model** `y = sum(c_i * x_i)` with independent inputs: `S1 = ST = c_i² * var_i / var(y)`, summing to one.
- Add a dummy input that the model ignores. Its total index gives the noise floor; anything at that level is negligible.
- Fix the "unimportant" inputs, rerun with the rest, and overlay the two output distributions. They should be indistinguishable.

## References

- [SALib basics](https://salib.readthedocs.io/en/latest/user_guide/basics.html)
- [SALib API](https://salib.readthedocs.io/en/latest/api.html)
- [SciPy sobol_indices](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.sobol_indices.html)
