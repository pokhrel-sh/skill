---
name: build-monte-carlo-simulations
description: Build Monte Carlo estimators with honest error bars, correct dependence between inputs and a stopping rule that does not bias the answer. Use when an estimate jumps between runs, when someone asks how many samples are enough, when zero failures were seen in N trials, when correlated inputs are needed, or when a simulated tail looks too thin. Not for shrinking the error at fixed cost, see reduce-monte-carlo-variance.
license: MIT
metadata:
  subcategory: models
  technologies: python, numpy, scipy
  stage: implement
  level: mid
  environment: any
  tools: numpy
  outputs: estimator with confidence interval, sample-size calculation, convergence record
  related: reduce-monte-carlo-variance, manage-random-streams-reproducibly, quantify-simulation-uncertainty, ensure-numerical-stability
  version: '1.0'
  provenance: original
---

# Build Monte Carlo simulations

End state: every reported number comes with a standard error, a sample size chosen in advance, and a check against a case with a known answer.

## Workflow

1. **Write the target as an expectation or probability**, then a function `sample(rng, n)` returning one value per trial. Keep the raw per-trial values for the pilot run, since a mean alone hides heavy tails.
2. **Run a pilot of about 1,000 trials** and size the real run from it:
   - Mean with absolute half-width `h`: `n = (1.96 * s / h) ** 2`.
   - Probability `p` with relative error `r` (one standard error): `n = (1 - p) / (p * r**2)`. A 1-in-10,000 event at 10% needs about a million trials.
   - Zero events in `n` trials: the 95% upper bound is about `3 / n`, never zero.
3. **Model dependence explicitly.** Sampling each marginal independently usually makes the joint tail too thin.
4. **Vectorise in blocks** of perhaps 10^5 to 10^6 trials, and merge count, mean and sum of squared deviations with the pairwise (Chan) update rather than keeping running sums of squares, which lose digits when the mean is large relative to the spread.
5. **Report** estimate, standard error, `n`, seed and code version together.

## Correlated inputs

With a Gaussian copula, the correlation you feed the normals is not the one that comes out of the transformed variables. Match rank correlation, which survives monotone transforms:

```python
import numpy as np
from scipy import stats

rng = np.random.default_rng(7)
rho_s = 0.6                                  # target Spearman correlation
r = 2 * np.sin(np.pi * rho_s / 6)            # correlation to give the normals
z = rng.multivariate_normal([0, 0], [[1, r], [r, 1]], size=100_000)
u = stats.norm.cdf(z)
cost = stats.lognorm(s=0.5).ppf(u[:, 0])
delay = stats.gamma(a=2).ppf(u[:, 1])
print(stats.spearmanr(cost, delay).statistic)
```

A Gaussian copula has no tail dependence: extreme events become independent in the limit even at `r = 0.9`. Use a t copula when joint extremes drive the decision.

## Pitfalls

- **Peeking.** Stopping as soon as the interval looks narrow enough favours runs whose variance is underestimated so far. Fix `n` from the pilot, discard the pilot, or require a minimum `n` before testing the rule.
- **More samples do not fix discretisation.** A path simulated with step `h` has a bias that stays put as `n` grows. The interval then shrinks around the wrong number. Halve `h` separately, and split the budget so squared bias and variance are comparable.
- **Barriers checked only at step ends** miss crossings within the step, so knock-out and first-passage probabilities come out too low.
- **Infinite variance.** For a Pareto-like tail with index at or below 2, the sample standard error is meaningless and the running mean jumps for ever. Plot the running mean and the share of the total due to the largest sample.
- **Reusing the same trials to choose and to evaluate** the best option gives an optimistic value for the winner. Re-estimate it on fresh draws.

## Verify

- Swap in inputs with an exact answer: a European call under geometric Brownian motion against Black-Scholes, or `P(X + Y > c)` for normals. Agreement should be within about two standard errors, and 1,000 repeats should cover the truth about 95% of the time.
- Log-log plot of error against `n` has slope -1/2. A floor signals bias.
- For a martingale model, the discounted mean equals the starting value within its error.

## References

- [Art Owen, Monte Carlo theory, methods and examples](https://artowen.su.domains/mc/)
- [NumPy parallel random generation](https://numpy.org/doc/stable/reference/random/parallel.html)
