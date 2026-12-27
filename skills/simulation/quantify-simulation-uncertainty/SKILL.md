---
name: quantify-simulation-uncertainty
description: Propagate input, parameter, numerical and model uncertainty through a simulation and report intervals a decision-maker can use. Use when a single best-estimate run is about to drive a decision, error bars cover only random seeds, a probability of failure is quoted without its own uncertainty, or few expensive runs must support a 95/95 claim. Not for apportioning variance to inputs, see run-global-sensitivity-analysis.
license: MIT
metadata:
  subcategory: rigor
  technologies: python, scipy
  stage: design
  level: senior
  environment: any
  tools: scipy
  outputs: uncertainty budget, propagated distribution, separated aleatory and epistemic results
  related: run-global-sensitivity-analysis, calibrate-simulation-parameters, verify-and-validate-simulations, reduce-monte-carlo-variance, build-monte-carlo-simulations
  version: '1.0'
  provenance: original
---

# Quantify simulation uncertainty

End state: a budget listing every source of uncertainty with its size and basis, and a result stated so that ignorance and natural variability are not mixed.

## Workflow

1. **List the sources in a table** and leave none blank: input variability, parameters, numerical error (from grid and step studies), seed-to-seed noise, model form. "Not quantified" is a permitted entry; silence is not.
2. **Sort each as aleatory or epistemic.** Material strength varying between parts is aleatory. A fixed but unknown constant is epistemic: more data would shrink it.
3. **Assign distributions from evidence.** With only bounds, a uniform is itself an assumption. For epistemic quantities with nothing but limits, carry an interval.
4. **Choose propagation by cost and smoothness:**

   | Budget and problem | Method |
   |---|---|
   | Nearly linear over the input range | First-order: `var = J @ Sigma @ J.T` |
   | Thousands of runs | Monte Carlo or scrambled Sobol points |
   | 50 to 500 runs, smooth, up to about 10 inputs | Polynomial chaos or Gaussian-process surrogate with cross-validation |
   | A one-sided bound from few runs | Order statistics (Wilks) |
   | Rare failure | Importance sampling or subset simulation |

5. **Nest the loops when both kinds matter.** Sample epistemic parameters outside, variability inside. Each outer draw gives one distribution; plot the family, and state for example "failure probability between 0.1% and 2%".
6. **Combine only at the end**, and report which single source dominates. That is where the next money goes.

## The 59-run rule

The largest of `n` independent random runs exceeds the 95th percentile with probability `1 - 0.95**n`. That passes 95% at `n = 59`, for any continuous output distribution, whatever the number of inputs. Using the second-largest value needs 93 runs and is less erratic. The rule requires simple random sampling: Latin hypercube or Sobol points void the guarantee. A crashed run counts as an exceedance and cannot be replaced quietly.

## Pitfalls

- **Collapsing everything into one distribution** produces a probability that reads as frequency but is mostly ignorance. Two teams with the same data then disagree by orders of magnitude in the tail.
- **Seed replicates presented as uncertainty.** They measure one row of the table, frequently the smallest.
- **Independent sampling of fitted parameters.** Calibration leaves strong correlations; drawing from marginals visits combinations the data excluded and inflates the output spread. Sample the joint posterior.
- **A surrogate's own error omitted.** Validate on fresh points and add its error to the budget, particularly near thresholds.
- **Linearisation at a turning point** gives zero variance where the real spread is one-sided.
- **Latin hypercube error bars** computed with the independent-sample formula are wrong, normally far too wide. Repeat several independent hypercubes and use the spread of their means.
- **Extrapolation.** Intervals derived inside the validated range say nothing outside, where model-form error leads.

## Verify

- **Linear Gaussian case**: the propagated variance must equal `J @ Sigma @ J.T` to sampling error, including the correlation terms.
- **Product of independent lognormals** is lognormal, with log-variances that add. This tests nonlinear propagation and tail quantiles.
- **Wilks check**: draw 59 values from a known distribution 10,000 times; the maximum exceeds the true 95th percentile in about 95.2% of trials.
- Set all but one source to zero in turn. Independent contributions should sum approximately to the total variance; a large gap reveals interaction.
- Backtest: past predictions' 90% intervals contained the outcome about nine times in ten.

## References

- [JCGM 101, propagation of distributions by Monte Carlo](https://www.bipm.org/documents/20126/2071204/JCGM_101_2008_E.pdf)
- [SciPy quasi-Monte Carlo and Latin hypercube](https://docs.scipy.org/doc/scipy/reference/stats.qmc.html)
