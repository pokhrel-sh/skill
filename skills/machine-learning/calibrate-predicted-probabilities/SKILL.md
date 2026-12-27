---
name: calibrate-predicted-probabilities
description: Measure and repair probability calibration with reliability plots, proper scores and Platt, isotonic or temperature scaling on disjoint data. Use when a predicted 0.9 comes true only 70% of the time, when scores feed expected-value or threshold rules, after class weighting or downsampling, or when calibration decays in production. Not for picking the cut-off itself; see handle-class-imbalance.
license: MIT
metadata:
  subcategory: evaluation
  technologies: scikit-learn, pytorch
  stage: optimize
  level: mid
  environment: any
  tools: python, scikit-learn
  outputs: reliability plot, fitted calibrator, calibration monitor
  related: choose-ml-evaluation-metrics, handle-class-imbalance, detect-model-and-data-drift, analyze-model-errors-by-slice, compare-models-statistically
  version: '1.0'
  provenance: original
---

# Calibrate predicted probabilities

End state: among cases scored near p, a fraction near p turn out positive, overall and in the slices where money is decided, without losing ranking quality.

## Workflow

1. **Confirm that you need it.** If only the order is used, calibration changes nothing. It matters for expected value, for fixed thresholds, for combining models, and for showing people a percentage.
2. **Plot reliability with equal-count bins** and a histogram of the scores. Ten equal-width bins on a rare-event model put nearly everything in the first one. Draw an interval on each point.
3. **Read the shape**: an S-shaped curve means over- or under-confidence, a parallel offset means a wrong base rate, a jagged line means too little data.
4. **Hold out calibration data** used neither for training, early stopping nor testing. Keep its prevalence natural.
5. **Fit the simplest method that matches the shape** and compare log loss on the test set before and after.
6. **Ship the calibrator with the model as one versioned artefact.** Refit it whenever the model changes; an old calibrator on a new model is worse than none.

```python
from sklearn.calibration import CalibratedClassifierCV
from sklearn.frozen import FrozenEstimator

calibrated = CalibratedClassifierCV(FrozenEstimator(fitted), method="sigmoid")
calibrated.fit(X_calibration, y_calibration)
```

## Decisions

| Condition | Method |
|---|---|
| Neural classifier, multiclass | Temperature scaling: one parameter, never changes the predicted class |
| Small calibration set, S-shaped curve | Sigmoid (Platt) |
| Well over 1,000 calibration cases with enough positives, odd shape | Isotonic |
| Known change of prevalence, ranking intact | Prior correction of the log-odds; no refit |
| Only the base rate is off | Adjust the intercept only |

`method="temperature"` arrived in scikit-learn 1.8. `FrozenEstimator` replaces the former `cv="prefit"`; with it, all rows given to `fit` are used for calibration, and keeping them separate is up to you.

## Pitfalls

- **Expected calibration error depends on the binning**, and is biased upwards on small samples. A model that always predicts the base rate scores almost zero. Decide by log loss or Brier, and use the error as a description.
- **Isotonic creates ties.** Its steps collapse distinct scores into one value, so a top-200 cut may land inside a block of equal scores. Break ties with the raw score.
- **Isotonic can output exactly 0 or 1**, which makes log loss infinite on one surprise. Clip.
- **Overall calibration can hide opposite errors** in two segments that cancel out. Check by the slices that receive different decisions.
- **Correcting before the class mix is restored.** Validation data that was downsampled with the training set calibrates to the wrong world.
- **Averaging calibrated models** gives an under-confident ensemble. Calibrate after combining.

## Verify

- Log loss falls on the untouched test set, and AUC is unchanged for sigmoid (single calibrator) or nearly so for isotonic.
- Observed divided by expected positives lies within its interval of 1.0, in total and per decision slice.
- In production, plot the same ratio by week of prediction, using only matured labels, and alert when it leaves the band.

## References

- [scikit-learn: probability calibration](https://scikit-learn.org/stable/modules/calibration.html)
- [Guo et al.: On calibration of modern neural networks](https://arxiv.org/abs/1706.04599)
- [Niculescu-Mizil and Caruana: Predicting good probabilities with supervised learning](https://doi.org/10.1145/1102351.1102430)
