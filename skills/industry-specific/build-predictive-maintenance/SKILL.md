---
name: build-predictive-maintenance
description: Build a maintenance prediction system from sensor data and work orders that gives technicians enough warning at an acceptable false-alarm rate. Use when failures are rare or poorly labelled, a remaining-useful-life model looks great in cross-validation but not on new machines, or vibration alarms are ignored. Not for generic unsupervised methods; see detect-anomalies-without-labels.
license: MIT
metadata:
  subcategory: industrial
  technologies: python, sql
  stage: design
  level: senior
  environment: industrial analytics
  tools: scikit-learn, lifelines
  outputs: failure label set, baseline rules, model with cost analysis, alert workflow
  related: detect-anomalies-without-labels, prevent-data-leakage, store-time-series-with-timescaledb, integrate-plcs-with-opc-ua, analyze-spectra-with-fft
  version: '1.0'
  provenance: original
---

# Build predictive maintenance

End state: alerts arrive earlier than the lead time needed to act, technicians confirm most of them, and savings are counted against the present schedule.

## Workflow

1. **Choose the failure mode, not the asset.** "Bearing wear on feed pumps" is a project; "predict pump failures" is not. Rank modes by cost per year and by whether physics gives any warning. Electronics that fail at random give none.
2. **Fix the lead time.** If the part takes ten days to arrive and a stop must be planned three days ahead, an alert two days before failure is worth nothing. That sets the label window.
3. **Reconstruct labels from work orders** with a technician beside you. Separate failures from preventive replacements, inspections and cleaning. Record when it was noticed as distinct from when the order was typed.
4. **Treat machines that have not failed, or were replaced early, as censored.** Dropping them biases life estimates downward. Survival models use them properly.
5. **Set a baseline**: a fixed threshold, a trend on one physical feature, and age-based replacement. Many projects end here successfully.
6. **Model per window** using features computed under similar operating conditions. Normalise by load and speed first, or the model learns the production schedule.
7. **Evaluate by machine.** Use grouped, time-ordered splits, so no unit appears on both sides.
8. **Wire alerts into the maintenance system** with evidence attached, and require a finding code on closure. Those codes are your next labels.

## Decisions

| Data you have | Approach |
|---|---|
| No failures recorded | Physical thresholds, then deviation from each machine's own healthy baseline |
| Tens of failures of one mode | Survival model or a simple classifier with few features |
| Hundreds, comparable units | Gradient boosting on condition-normalised features |
| Dense run-to-failure histories | Remaining-useful-life regression, reported with intervals |

**Alert threshold:** alert when `p * (cost_failure - cost_planned) > (1 - p) * cost_inspection`. Then cap alerts at what the crew can inspect in a week.

## Vibration specifics

- One reading per minute of overall vibration cannot show a bearing defect. Capture raw bursts at more than twice the highest frequency of interest, commonly tens of kilohertz for envelope analysis, together with shaft speed.
- Defect frequencies scale with speed, so an outer race fault appears at a different hertz value on every speed. Analyse in orders.
- A sensor moved by a few centimetres or remounted with a magnet changes levels. Log sensor changes as events.

## Pitfalls

- **Overlapping windows from the same run in train and test** produce the famous near-perfect score.
- Features that encode the repair: temperature drops to ambient because the machine is already stopped. Cut the data before the operator's intervention.
- Accuracy means little with 0.1% positives. Report precision at the weekly inspection capacity, and the share of failures caught with sufficient lead time.
- Successful prevention destroys labels. Keep inspection findings as graded damage, not only "failed".
- Results from NASA's simulated turbofan data do not transfer to a real plant with maintenance and missing data. Use it for code checks.

## Verify

- Backtest as a replay on machines never seen in training: alerts per machine per month, caught failures, days of warning.
- Compare total cost with run-to-failure and with the current calendar schedule on the same period.
- Run silently for one or two months, with a technician judging each would-be alert.
- After release, track confirmed findings per alert. When fewer than about one in three is confirmed, expect crews to stop responding, and raise the threshold.

## References

- [NASA C-MAPSS simulated engine data](https://data.nasa.gov/dataset/cmapss-jet-engine-simulated-data)
- [lifelines survival analysis](https://lifelines.readthedocs.io/en/latest/)
- [scikit-learn GroupKFold](https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.GroupKFold.html)
