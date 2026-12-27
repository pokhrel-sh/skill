---
name: compare-models-statistically
description: Decide whether one model beats another using paired tests, cluster-aware bootstraps, seed variance and multiple-comparison control. Use when a new model is 0.4 points better and someone asks if it is real, when results flip between seeds, when folds were compared with a t-test, or when twenty variants were tried. Not for live traffic experiments; see analyze-ab-tests.
license: MIT
metadata:
  subcategory: evaluation
  technologies: scipy, statsmodels
  stage: test
  level: senior
  environment: any
  tools: python
  outputs: paired difference with interval, decision against a preset margin, power estimate
  related: analyze-ab-tests, choose-ml-evaluation-metrics, split-data-for-honest-evaluation, tune-hyperparameters-efficiently, build-llm-evaluation-suites
  version: '1.0'
  provenance: original
---

# Compare models statistically

End state: a sentence such as "B is better by 0.8 points, 95% interval 0.2 to 1.4, over 1,300 users and 5 seeds; our margin was 0.5", instead of two averages.

## Workflow

1. **Set the margin before looking**: the smallest gain that would pay for the switch, and whether the claim is superiority or "not worse by more than M".
2. **Pair everything.** Score both models on the same rows and work with per-row differences. Pairing removes the shared difficulty of the examples. Two overlapping separate intervals do *not* show the absence of a difference.
3. **Resample the unit of independence**: user, document, patient. Row-level resampling on clustered data gives intervals that are too narrow.
4. **Separate the two sources of noise.** Test-set resampling covers *which examples*; retraining with several seeds covers *which run*. A claim about a method needs both, a claim about one shipped checkpoint only the first.
5. **Report the difference and its interval**, then compare that with the margin.
6. **Correct for the number of things tried**, including variants you dropped. Confirm the winner once on a fresh set.

`scripts/paired_cluster_bootstrap.py` does steps 2, 3 and 5 for any per-example score, using only the standard library. It prints the difference, interval, sign-flip p-value and the smallest difference the set can detect:

```bash
python3 scripts/paired_cluster_bootstrap.py scores.csv --a base --b new --cluster user_id
```

## Decisions

| Comparison | Method |
|---|---|
| Accuracy of two fixed classifiers, independent rows | McNemar on the discordant pairs, exact if under about 25 |
| Metric that is not a mean (F1, AUC, NDCG over the set) | Paired bootstrap recomputing the *whole* metric in each resample |
| Two training procedures, small data | Corrected resampled t-test, or 5x2 cross-validation |
| Several models over many datasets | Friedman with post-hoc ranks |
| "Is the cheap one good enough?" | Non-inferiority: the interval's lower end lies above -M |

For k-fold differences, replace the variance factor `1/k` by `1/k + n_test/n_train`. The plain version treats overlapping training sets as independent and finds differences that are not there.

## Pitfalls

- **Non-significant is not equal.** With 2,000 independent rows and 10% of predictions differing, the standard error of the accuracy gap is about 0.7 points, so a true 0.4-point gain will usually be missed. Look at the detectable difference.
- **`multipletests` defaults to Holm-Sidak** in statsmodels, not Bonferroni or false-discovery rate. Name the method explicitly.
- **McNemar on rows with several per user** has the same clustering fault as a naive bootstrap.
- **Best seed against average seed.** Give both sides the same number of runs and the same tuning budget.
- **A reused benchmark** wears out: after dozens of selections, the leader's margin partly reflects fitting that set.
- **Percentile bootstrap with few clusters** (under about 30) is too narrow. Use an exact sign-flip test, or gather more clusters.

## Verify

- Compare a model with a retrained copy of itself. The procedure should report no difference about 95 times in 100.
- Row-level and cluster-level intervals are both printed; if they differ greatly, the cluster version is the one reported.
- The analysis code, the margin and the list of all variants are committed before the final test set is opened.

## References

- [Dietterich: Approximate statistical tests for comparing supervised classification learning algorithms](https://doi.org/10.1162/089976698300017197)
- [Nadeau and Bengio: Inference for the generalization error](https://doi.org/10.1023/A:1024068626366)
- [Bouthillier et al.: Accounting for variance in machine learning benchmarks](https://arxiv.org/abs/2103.03098)
