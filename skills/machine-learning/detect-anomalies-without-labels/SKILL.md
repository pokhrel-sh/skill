---
name: detect-anomalies-without-labels
description: Build unsupervised anomaly detection with a definition of normal, contextual features, alert-budget thresholds and a small audited label set for evaluation. Use when there are no fraud, fault or intrusion labels, when an isolation forest flags 5% of everything, when alerts are ignored, or when nobody can say how good the detector is. Not for rare but labelled classes; see handle-class-imbalance.
license: MIT
metadata:
  subcategory: modeling
  technologies: scikit-learn
  stage: implement
  level: mid
  environment: any
  tools: python
  outputs: anomaly scorer, threshold tied to alert budget, audited precision estimate
  related: handle-class-imbalance, detect-model-and-data-drift, build-time-series-forecasts, build-labeling-pipelines, monitor-data-freshness-and-volume
  version: '1.0'
  provenance: original
---

# Detect anomalies without labels

End state: a ranked list of odd cases cut at the number people can investigate, with precision estimated from investigated samples rather than assumed.

## Workflow

1. **Write three example anomalies with a domain expert** and say which kind each is: a single extreme point, a value odd for its context (warm at night), or an odd sequence. The kind determines the features.
2. **Encode context before choosing a model.** Residual from the expected value for that machine, hour and load beats raw values. A plain robust z-score on a good residual often outperforms a clever model on raw columns.
3. **Pick a clean reference period** and remove known incidents and maintenance. Training on contaminated data teaches that faults are normal.
4. **Score with two unlike methods**, for example a per-feature robust z-score `0.6745 * (x - median) / MAD` and an isolation forest. Compare the ranks; investigate disagreements.
5. **Set the threshold from capacity**: if operators can check 10 a day, use the quantile that yields 10 a day on a past month.
6. **Collect verdicts** for the alerts *and* for a random sample below the threshold. The second group is the only view of what you miss.
7. **Switch to a supervised model** once there are a few hundred confirmed cases, keeping the detector for novel ones.

## Decisions

| Data | Begin with |
|---|---|
| One metric with seasonality | Forecast residual plus a robust threshold |
| Tens of mixed numeric columns | Isolation forest |
| Local density varies (several operating modes) | Local outlier factor per mode |
| Correlated sensors | PCA reconstruction error or Mahalanobis with a robust covariance |
| Images, audio, long sequences | Distance in a pretrained embedding space |

## Pitfalls

- **`contamination` changes nothing about the ranking.** It only moves the cut between -1 and 1, so tuning it is choosing an alert rate under another name. Use `score_samples` and your own threshold.
- **scikit-learn scores are inverted**: lower `score_samples` means more abnormal. Half of all "bad" detectors are a sign error.
- **`LocalOutlierFactor` cannot score new data** unless created with `novelty=True`, and then must not be used on its training rows.
- **Unusual is not important.** The top hits are often data faults: unit changes, defaults such as 9999, daylight-saving gaps. Route those to data-quality checks first.
- **Irrelevant columns drown the signal** in distance-based methods. Ten informative columns with a hundred noisy ones usually ranks worse than the ten alone.
- **One incident produces a thousand alerts.** Group by entity and time before counting precision.
- **Injected synthetic anomalies** measure recovery of what you imagined. Report them apart from audited results.

## Verify

- Precision among the top N with an interval, from human verdicts, on a period after training.
- Known past incidents rank above the threshold, with the lead time for each.
- Alerts per day over a normal month stay within the budget, including weekends and month end.
- Refit with another seed: the top-100 overlap is high; if not, raise the number of trees.

## References

- [scikit-learn: novelty and outlier detection](https://scikit-learn.org/stable/modules/outlier_detection.html)
- [NIST: detection of outliers, modified z-score](https://www.itl.nist.gov/div898/handbook/eda/section3/eda35h.htm)
- [Liu, Ting and Zhou: Isolation Forest](https://doi.org/10.1109/ICDM.2008.17)
