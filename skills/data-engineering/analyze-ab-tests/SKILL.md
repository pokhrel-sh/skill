---
name: analyze-ab-tests
description: Analyse controlled experiments correctly, covering sample ratio mismatch, power, the right variance for ratio metrics, peeking, CUPED and multiple comparisons. Use when a test looks significant after two days, when variant sizes differ, when a result fails to repeat after launch, when choosing sample size, or when asked whether to ship. Not for comparing ML models offline; see compare-models-statistically.
license: MIT
metadata:
  subcategory: analytics
  technologies: statistics, python, sql
  stage: test
  level: senior
  environment: any
  tools: python, scipy
  outputs: pre-registered plan, validity checks, effect estimate with interval, decision
  related: design-event-tracking-plans, compare-models-statistically, define-semantic-metrics-layer, manage-feature-flag-lifecycle
  version: '1.0'
  provenance: original
---

# Analyze A/B tests

End state: a decision supported by an effect size and its interval, from an experiment whose assignment and logging were shown to be valid first.

## Before the test

1. Write down one primary metric, the guardrails, the randomisation unit, the minimum effect worth shipping, and the end date.
2. Compute the size per arm. For 80% power at a two-sided 5% level, use `n = 16 * variance / delta^2`, with `delta` as an absolute difference. For a conversion rate `p`, variance is `p * (1 - p)`. Detecting 5.0% to 5.25% needs about 122,000 users per arm. If traffic cannot supply that in 4-6 weeks, choose a bigger change or a metric with less variance.
3. Run whole weeks, two or more, since weekday mix changes behaviour.

## Workflow

1. **Test the split before looking at any metric:**

   ```python
   from scipy.stats import chisquare

   control, treatment = 50_912, 49_301
   total = control + treatment
   p = chisquare([control, treatment], f_exp=[total / 2, total / 2]).pvalue
   assert p > 0.001, f"sample ratio mismatch, p={p:.2e}: do not interpret results"
   ```

   These counts look harmless and fail. A mismatch means users are missing non-randomly, and no reweighting repairs that. Look at redirects, crashes in one arm, bot filters, and exposure logged at different points.
2. **Count users from exposure**, logged at the same moment in both arms, not from assignment if most never reached the changed screen.
3. **Match the variance to the randomisation unit.** If users are randomised but the metric is per session or per page view, rows are not independent and a plain t-test gives false positives. Aggregate per user, or use the delta method or a bootstrap over users.
4. **Reduce noise with CUPED**, using the same metric from *before* exposure as the covariate. Variance falls by the squared correlation, so a correlation of 0.7 halves it. Anything measured after exposure introduces bias.
5. **Report the interval**, for the absolute and relative effect, and compare it with the minimum effect from the plan.
6. **Decide** using the table.

| Interval | Decision |
|---|---|
| Entirely above the minimum effect, guardrails fine | Ship |
| Above zero, includes effects below the minimum | Ship only if it is cheap to maintain |
| Includes zero and the minimum effect | Inconclusive, not "no effect". Extend only if planned |
| Entirely inside plus or minus the minimum effect | No meaningful effect. Remove the change |

## Pitfalls

- **Checking daily and stopping at p < 0.05** raises the false-positive rate several times over. Look once, or use a sequential method designed for it.
- **Twenty metrics give one false positive on average.** Only the primary one decides. Correct the others or label them exploratory.
- **Changing the traffic split mid-test** mixes days with different shares and can reverse the result (Simpson's paradox). Analyse per ramp stage.
- **Winners are overestimated.** Significant results from small tests exaggerate the effect. Expect a smaller one after launch.
- **Segments found afterwards** are hypotheses for the next test.
- **Interference.** Marketplaces, social features and shared inventory leak treatment into control. Randomise by region, cluster or time instead.
- **Heavy tails.** One large buyer decides revenue tests. Set a cap in the plan, not after seeing the data.

## Verify

- Run an A/A test through the same pipeline. Over many simulated splits, p-values are uniform and about 5% fall below 0.05.
- Recompute the primary metric from raw data in independent SQL.
- Pre-period values show no difference between arms.

## References

- [Diagnosing sample ratio mismatch (KDD 2019)](https://exp-platform.com/Documents/2019_KDDFabijanGupchupFuptaOmhoverVermeerDmitriev.pdf)
- [CUPED (WSDM 2013)](https://exp-platform.com/Documents/2013-02-CUPED-ImprovingSensitivityOfControlledExperiments.pdf)
- [Applying the delta method in metric analytics](https://arxiv.org/abs/1803.06336)
- [Always valid inference](https://arxiv.org/abs/1512.04922)
