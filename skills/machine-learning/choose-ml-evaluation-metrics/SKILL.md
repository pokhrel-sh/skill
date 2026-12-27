---
name: choose-ml-evaluation-metrics
description: Select one decision metric plus guardrails for classification, ranking, regression or probabilities, with averaging and thresholds matched to use. Use when AUC and F1 disagree, when accuracy hides a useless model, when macro and micro scores tell different stories, or when stakeholders cannot interpret the reported number. Not for significance testing of a difference; see compare-models-statistically.
license: MIT
metadata:
  subcategory: evaluation
  technologies: scikit-learn
  stage: design
  level: mid
  environment: any
  tools: python, scikit-learn
  outputs: metric specification, scoring function with tests, reporting template
  related: compare-models-statistically, calibrate-predicted-probabilities, frame-business-problem-as-ml-task, analyze-model-errors-by-slice, evaluate-retrieval-quality
  version: '1.0'
  provenance: original
---

# Choose ML evaluation metrics

End state: a written specification naming one deciding metric, its exact computation, and two or three guardrails that can veto a winner.

## Workflow

1. **Classify the output's use**: hard decision, ranked list, probability fed into arithmetic, or a quantity. The use selects the family; the model type does not.
2. **Write the deciding metric as an operating point.** "Recall at precision of at least 0.9" or "precision in the top 200 per day" can be acted on. A threshold-free area cannot.
3. **Specify the computation**: positive class, unit (row, user, day), averaging, tie handling, missing predictions, and the population's prevalence.
4. **Add guardrails**: the worst important slice, calibration, latency, and a safety count.
5. **Test the scorer** on tiny cases worked out by hand: all correct, all wrong, constant output, one class absent.
6. **Check that it can move.** Compare the smallest useful improvement with the metric's bootstrap interval. If the interval is wider, choose a denser metric or a bigger test set.

## Decisions

| Use | Deciding metric | Why not the usual one |
|---|---|---|
| Rare positives, limited reviewers | Precision and recall at capacity | ROC AUC is dominated by the easy negatives |
| Order matters across all thresholds | ROC AUC, or average precision when rare | F1 judges a single arbitrary cut |
| Probability multiplies money | Log loss or Brier, plus a reliability plot | AUC ignores scale: squaring the scores leaves it unchanged |
| Costs known | Expected cost at the tuned threshold | F1 assumes that precision and recall matter equally |
| Search or recommendations | NDCG or recall at the visible depth | Accuracy has no notion of position |
| Regression, errors cost in proportion | MAE | RMSE is driven by a few outliers |
| Regression, large misses are disastrous | RMSE or a high quantile of absolute error | MAE hides the tail |

When A leads on AUC and B on F1, the thresholds are usually untuned. Tune each on validation, then compare at the operating point.

## Pitfalls

- **Micro-averaged F1 in single-label multiclass equals accuracy.** Reporting both adds nothing. Macro treats a class with 12 examples like one with 12,000, so give it an interval.
- **Average precision depends on prevalence.** Scores from datasets with different base rates cannot be compared, and downsampling negatives inflates it.
- **Brier scale.** scikit-learn halves it for binary problems but keeps the 0-2 range for multiclass (`scale_by_half="auto"`), so numbers from the two settings differ by convention.
- **Averaging per-group AUC against pooling.** Pooled AUC may look high merely because groups have different base rates while ranking *within* each group is random. If the action is chosen within a user, average per user.
- **R² across datasets.** It depends on the target's variance; the same error looks better on a wider range.
- **`predict` instead of `predict_proba`** passed to `roc_auc_score` yields a plausible but wrong value based on a single threshold.
- **Optimising the reported metric's threshold on the test set** makes the operating point unattainable later.

## Verify

- The constant and random predictors get the values theory predicts.
- Two engineers implement the specification separately and agree to six decimals on one prediction file.
- For past launches, the direction of the offline change matched the online result; if it did not, the metric is a poor proxy and the specification says so.

## References

- [scikit-learn: metrics and scoring](https://scikit-learn.org/stable/modules/model_evaluation.html)
- [Saito and Rehmsmeier: precision-recall is more informative than ROC on imbalanced data](https://doi.org/10.1371/journal.pone.0118432)
- [Gneiting and Raftery: Strictly proper scoring rules](https://doi.org/10.1198/016214506000001437)
