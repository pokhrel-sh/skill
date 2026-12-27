---
name: reduce-monte-carlo-variance
description: Cut Monte Carlo error at fixed cost with common random numbers, control variates, stratification, importance sampling or quasi-random points, and prove the estimate is still unbiased. Use when more samples are too expensive, two scenarios cannot be told apart, rare events never appear, importance weights explode, or Sobol sampling shows no gain. Not for building the estimator itself, see build-monte-carlo-simulations.
license: MIT
metadata:
  subcategory: rigor
  technologies: python, numpy, scipy
  stage: optimize
  level: senior
  environment: any
  tools: numpy, scipy
  outputs: variance-reduced estimator, efficiency ratio, bias check
  related: build-monte-carlo-simulations, manage-random-streams-reproducibly, simulate-queues-and-service-systems, quantify-simulation-uncertainty
  version: '1.0'
  provenance: original
---

# Reduce Monte Carlo variance

End state: a measured gain in `1 / (variance * cpu_time)` over plain sampling, with the same mean and a valid error estimate.

## Decisions

| Goal | Technique | Works when |
|---|---|---|
| Difference between two designs | Common random numbers | Both respond in the same direction to each draw |
| Mean, with a related quantity of known mean | Control variate | Correlation above about 0.7; the variance factor is `1 - rho²` |
| Mean of a smooth function, up to tens of dimensions | Scrambled Sobol points | Effective dimension is low |
| Mean dominated by a few additive inputs | Latin hypercube or stratification | Little interaction |
| Probability below about 1e-4 | Importance sampling, splitting | A shift towards the event is known, or staged levels exist |
| Mean of a monotone function | Antithetic pairs | Never for symmetric functions |

## Workflow

1. **Measure the baseline**: variance per sample and seconds per sample. A technique that halves variance and triples cost is a loss.
2. **Start with common random numbers** for comparisons. It is nearly free. Analyse *paired differences*, or the gain vanishes from the interval.
3. **Add a control variate**: estimate `b = cov(Y, C) / var(C)` in a pilot, then average `Y - b*(C - known_mean)`.
4. **For rare events, move the sampling density onto the event** and weight by the likelihood ratio, in logs:

   ```python
   import numpy as np

   rng = np.random.default_rng(3)
   n, c = 100_000, 5.0
   x = rng.normal(c, 1.0, n)                    # proposal centred on the threshold
   w = np.exp(-c * x + c * c / 2) * (x > c)     # target N(0,1) over proposal N(c,1)
   print(w.mean(), w.std(ddof=1) / n**0.5)      # P(Z > 5) = 2.867e-07
   ```

   Plain sampling of the same size returned zero hits.
5. **Use quasi-random points properly**: scrambled, sample size a power of two, first point kept. Obtain the error bar from about 10 independent scramblings, not from the points' standard deviation.

## Pitfalls

- **Sobol with a round number.** On a smooth five-dimensional product, 1,024 scrambled points had an RMS error of 0.0003, while 1,000 points gave 0.0011 and skipping the first point gave 0.0008. Plain Monte Carlo gave 0.023. SciPy only warns.
- **Proposal with lighter tails than the target.** The estimate looks stable and is wrong until one enormous weight arrives. Keep the proposal at least as wide, or mix in 10% of the original density, which bounds every weight by 10.
- **Effective sample size** `sum(w)² / sum(w²)` diagnoses weights for the whole distribution. For a rare-event target compute the relative error of the estimate instead: a good proposal may have a low value here.
- **Antithetic variates on a symmetric function** double the variance: for `(u - 0.5)²`, pairs return identical values at twice the cost.
- **Desynchronised common random numbers.** One extra draw in scenario B shifts everything after it, and correlation falls to zero. Assign streams per purpose and per entity.
- **High-dimensional importance sampling** degrades exponentially as weights multiply. Shift only the few directions that lead to failure, or use splitting.
- **Tuning the proposal and estimating on the same draws** introduces bias. Adapt on a pilot, then freeze.

## Verify

- The new estimator agrees with plain sampling within combined errors on an easier version, for example a threshold of 2 instead of 5.
- Gaussian tail probabilities against `scipy.stats.norm.sf`.
- The mean of the weights over *all* samples, not only hits, is 1 within its error. A value clearly below 1 means that the proposal misses part of the target.
- Repeat the full estimator 200 times: the spread of results equals the reported standard error. This one test catches most mistakes in quasi-random and weighted error bars.
- Report variance ratio and time ratio side by side.

## References

- [Art Owen, Monte Carlo theory, methods and examples](https://artowen.su.domains/mc/)
- [SciPy Sobol engine](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.qmc.Sobol.html)
