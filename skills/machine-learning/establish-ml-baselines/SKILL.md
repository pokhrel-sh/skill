---
name: establish-ml-baselines
description: Build the ladder of trivial, heuristic and simple-model baselines that a proposed model must beat, scored on the same split with uncertainty. Use when a result such as "92% accuracy" has no comparison point, when a deep model is proposed first, or when a new model barely improves on production. Not for testing whether two models differ; see compare-models-statistically.
license: MIT
metadata:
  subcategory: framing
  technologies: scikit-learn
  stage: discover
  level: mid
  environment: any
  tools: python, scikit-learn
  outputs: baseline table, reusable evaluation script, target score
  related: frame-business-problem-as-ml-task, decide-when-not-to-use-ml, compare-models-statistically, choose-ml-evaluation-metrics, split-data-for-honest-evaluation
  version: '1.0'
  provenance: original
---

# Establish ML baselines

End state: one table where every candidate sits beside the constant, the current process, a one-feature rule and a small tabular model, all produced by the same script.

## Workflow

1. **Freeze the split and the scoring function first.** A baseline scored on another split is not a baseline. Store row IDs, not a random seed: the seed gives different rows once the table grows.
2. **Climb the ladder, cheapest first:**

   | Rung | Classification | Regression or forecast |
   |---|---|---|
   | Constant | Training prevalence | Median for MAE, mean for RMSE |
   | Incumbent | Today's rules or human decisions, replayed | Current spreadsheet or planner |
   | One feature | Best single column as a score | Last value, or the value one season ago |
   | Simple model | Regularised logistic regression | Ridge |
   | Default booster | Untuned gradient boosting | The same |

3. **Match the constant to the metric.** `DummyClassifier(strategy="prior")` is right for log loss and Brier. A median beats a mean on MAE, so quoting the mean makes a weak model look good.
4. **Replay the incumbent on the same rows**, with only the information it had then. Its logged outcomes are often biased by its own actions, so record coverage as well as score.
5. **Bootstrap an interval for each rung** by resampling the independent unit (customer, not row).
6. **Fix the bar before training**: "beats the default booster by more than the interval width, at no more than twice its serving cost."

```python
from sklearn.dummy import DummyClassifier
from sklearn.model_selection import cross_validate

scores = cross_validate(
    DummyClassifier(strategy="prior"), X, y, cv=folds,
    scoring=["neg_log_loss", "average_precision", "roc_auc"],
)
```

## Reading the ladder

- **Constant and booster are close**: the features carry little signal, or the label is noisy. More model will not help.
- **One feature almost matches the booster**: check it for leakage before celebrating; if clean, ship the rule.
- **Linear beats the booster**: too few rows, or a trend outside the training range that trees cannot extrapolate.
- **Everything ties near the top**: you are at label noise. Measure how often two annotators agree; that is close to the ceiling.

## Pitfalls

- Average precision has a floor equal to prevalence, not 0.5. A value of 0.30 is excellent at 1% positives and poor at 28%.
- ROC AUC of a constant is 0.5, but accuracy of a constant is the majority share: 95% on a 95:5 problem.
- Tuning the new model for a week against an untouched baseline measures effort. Give the strongest baseline the same search budget.
- R² can be negative on held-out data. That means worse than predicting the test mean, not a bug.

## Verify

- Shuffle `y` in training and rerun the ladder: every rung falls back to the constant. If one does not, the evaluation leaks.
- The table regenerates from one command, and the constant rung equals the hand-computed value.

## References

- [scikit-learn: dummy estimators](https://scikit-learn.org/stable/modules/model_evaluation.html#dummy-estimators)
- [Google: Rules of Machine Learning](https://developers.google.com/machine-learning/guides/rules-of-ml)
- [Dacrema et al.: Are we really making much progress?](https://arxiv.org/abs/1907.06902)
