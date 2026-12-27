---
name: handle-class-imbalance
description: Handle rare positives through metric choice, thresholds and costs first, then weighting or sampling with a probability correction. Use when a classifier predicts the majority class for everything, when accuracy is 99% but recall is zero, when SMOTE or class weights are being considered, or when probabilities became inflated after rebalancing. Not for unlabelled rare events; see detect-anomalies-without-labels.
license: MIT
metadata:
  subcategory: data
  technologies: scikit-learn, lightgbm, xgboost
  stage: implement
  level: mid
  environment: any
  tools: python, scikit-learn
  outputs: tuned threshold, imbalance comparison table, corrected probabilities
  related: calibrate-predicted-probabilities, choose-ml-evaluation-metrics, split-data-for-honest-evaluation, detect-anomalies-without-labels, train-gradient-boosted-trees
  version: '1.0'
  provenance: original
---

# Handle class imbalance

End state: a model trained on the natural distribution where possible, with an explicit threshold from costs or capacity, and evidence that any resampling beat that.

## Workflow

1. **Count positives, not the ratio.** A 1:1000 ratio with 50,000 positives is an ordinary problem. A 1:10 ratio with 60 positives is a small-data problem that no resampling repairs.
2. **Check that it is not just the threshold.** `predict` cuts at 0.5, and with 0.5% prevalence a well-calibrated model may never exceed that. Plot precision and recall over thresholds before changing the training data.
3. **Set the baseline**: an unweighted proper loss (log loss) plus a tuned threshold.
4. **Tune the threshold inside cross-validation:**

   ```python
   from sklearn.metrics import make_scorer
   from sklearn.model_selection import TunedThresholdClassifierCV

   def value(y_true, y_pred):
       tp = ((y_true == 1) & (y_pred == 1)).sum()
       fp = ((y_true == 0) & (y_pred == 1)).sum()
       return 200 * tp - 5 * fp

   model = TunedThresholdClassifierCV(base, scoring=make_scorer(value), cv=5)
   ```

   Its default objective is balanced accuracy, which is rarely your cost structure.
5. **Only then try** class weights, negative downsampling or focal loss, one at a time, on the same untouched validation prevalence.
6. **Correct the probabilities** if you changed the class mix.

## Decisions

| Situation | Do |
|---|---|
| Millions of negatives, training too slow | Keep all positives, sample negatives at rate `b`, correct afterwards |
| Need ranking only | Weights or sampling are fine; skip the correction |
| Need probabilities | Leave the mix alone, or correct and recheck calibration |
| Mini-batch deep learning, batches with no positives | Balanced batch sampler, then prior correction |
| Fewer than about 100 positives | Simpler model, more labels, repeated grouped cross-validation |

With negatives kept at rate `b`, the original-scale probability is `p = b * ps / (b * ps - ps + 1)`, where `ps` is the model's output.

## Pitfalls

- **SMOTE rarely beats a tuned threshold with a strong learner**, and it interpolates nonsense between categories, integers and high-dimensional points. Treat it as a candidate to be tested, never a default. It must run inside each training fold (`imblearn.pipeline.Pipeline`, not scikit-learn's).
- **`scale_pos_weight` and `is_unbalance` distort probabilities.** LightGBM forbids using both. The XGBoost guide says not to rebalance when you need the right probability, and to set `max_delta_step` (for example 1) if training struggles to converge.
- **ROC AUC flatters.** At 0.5% prevalence, a 1% false-positive rate is about two false alarms per true case even at 100% recall.
- **Precision does not transfer between prevalences.** A figure from a balanced test set is meaningless in production; recompute it at the live base rate.
- **Early stopping on a fold with ten positives** follows noise. Stop on log loss and check the count.

## Verify

- Compare plain, weighted and sampled variants with thresholds tuned for each. Untuned comparisons at 0.5 always favour resampling.
- The mean predicted probability on natural-mix validation data equals the observed positive rate within its interval.
- At the chosen threshold, alerts per day match the reviewers' capacity on a replayed week.

## References

- [scikit-learn: tuning the decision threshold](https://scikit-learn.org/stable/modules/classification_threshold.html)
- [Elor and Averbuch-Elor: To SMOTE, or not to SMOTE?](https://arxiv.org/abs/2201.08528)
- [XGBoost: notes on parameter tuning](https://xgboost.readthedocs.io/en/stable/tutorials/param_tuning.html)
