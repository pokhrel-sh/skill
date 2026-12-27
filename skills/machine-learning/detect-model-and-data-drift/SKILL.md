---
name: detect-model-and-data-drift
description: Monitor deployed models with layered checks on pipelines, inputs, predictions and delayed labels, using effect sizes and thresholds derived from history. Use when a model degraded unnoticed, when a drift dashboard is always red, when labels arrive weeks late, or when choosing between PSI, KS and performance alerts. Not for values that differ between training and serving code; see prevent-training-serving-skew.
license: MIT
metadata:
  subcategory: production
  technologies: python, evidently
  stage: operate
  level: senior
  environment: cloud
  tools: python, monitoring system
  outputs: monitoring specification, tuned thresholds, drift runbook
  related: prevent-training-serving-skew, monitor-data-freshness-and-volume, calibrate-predicted-probabilities, build-ml-pipelines-and-registries, validate-data-quality-with-expectations
  version: '1.0'
  provenance: original
---

# Detect model and data drift

End state: few alerts, each naming a likely cause and an action, with thresholds that would have caught past incidents and stayed quiet otherwise.

## Workflow

1. **Rank the signals by how close they are to harm:**

   | Layer | Signal | Delay |
   |---|---|---|
   | Pipeline | Freshness, volume, null rate, new categories | Minutes |
   | Predictions | Score distribution, positive rate, share of fallback answers | Hours |
   | Inputs | Shift in the most important features | Hours to days |
   | Outcome | Metric and calibration on matured labels | Days to months |

   Page on the first two. Report the third. Decide on the fourth.
2. **Buy early labels.** Send a small random sample of recent predictions, say 50-200 a week, for manual labelling. It beats every proxy when natural labels take a month.
3. **Choose the reference deliberately**: a fixed validation window for "different from what we trained on", and the same weekday in previous weeks for "something broke today".
4. **Measure size, not significance.** With a million rows a KS test rejects for trivial differences. Use PSI, Wasserstein distance scaled by the standard deviation, or Jensen-Shannon distance.
5. **Set thresholds by replay.** Compute the statistic for each day of the last six months. Put the limit above normal variation, and check that known incidents exceed it.
6. **Weight by importance.** Drift in a feature the model ignores is not an alert.
7. **Attach a runbook** to each alert.

## From alert to action

| Pattern | Probable cause | Action |
|---|---|---|
| One feature jumps overnight | Upstream change, unit or default value | Fix the source; do not retrain on broken data |
| Many features move together | New market, campaign or client version | Evaluate that segment separately |
| Inputs shift, outcome metric stable | Harmless covariate shift | Widen the reference |
| Inputs stable, metric falls | The relationship itself changed | Retrain on recent data, revisit features |
| Positive rate moves, ranking holds | Changed base rate | Recalibrate |

## Pitfalls

- **PSI has a noise floor.** Without any drift its expected value is about `(bins - 1) * (1/n + 1/m)`. Ten bins with 200 rows on each side already give 0.09, close to the folklore "0.1 means moderate". Raise the sample size before believing the 0.1 and 0.25 cut-offs.
- **Tool defaults switch with sample size.** Evidently uses statistical tests up to 1,000 reference rows and distance measures with a 0.1 threshold beyond that, so scores change meaning when the window grows.
- **Fifty daily tests at 5%** produce two or three alarms a day from chance. Alert on persistence, such as three consecutive windows.
- **Nulls are often excluded from drift tests**, so a column that turned 40% empty can look stable. Monitor the null rate separately.
- **Unmatured labels resemble decay.** The latest weeks always look low on positives; compare only equal label ages.
- **Your own action changes the outcome.** If flagged customers get a discount and stay, precision appears to collapse. Keep a small untreated control group.

## Verify

- Inject faults into a replayed day (multiply a column by 100, drop a category, set 30% to null): each raises the right alert within the target time.
- Over the last quarter, count alerts and the share that led to an action. Below about half, tighten or delete.
- The weekly labelled sample's metric agrees with the metric from matured labels once those arrive.

## References

- [Evidently: how data drift detection works](https://docs.evidentlyai.com/metrics/explainer_drift)
- [Rabanser et al.: Failing loudly, detecting dataset shift](https://arxiv.org/abs/1810.11953)
- [Google Cloud: MLOps, performance monitoring and triggers](https://docs.cloud.google.com/architecture/mlops-continuous-delivery-and-automation-pipelines-in-machine-learning)
