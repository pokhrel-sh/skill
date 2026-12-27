---
name: prevent-training-serving-skew
description: Eliminate differences between features, preprocessing and model versions in training and in production through logged serving features, shared transforms and parity tests. Use when offline metrics are good but live results are poor from day one, when features are computed in SQL for training and in application code for serving, or when a default value hides a failed lookup. Not for gradual change over time; see detect-model-and-data-drift.
license: MIT
metadata:
  subcategory: production
  technologies: python, sql
  stage: debug
  level: senior
  environment: backend service
  tools: python, sql client
  outputs: skew report by feature, shared transform package, parity test in CI
  related: detect-model-and-data-drift, prevent-data-leakage, build-ml-pipelines-and-registries, engineer-tabular-features, serve-models-at-low-latency
  version: '1.0'
  provenance: original
---

# Prevent training-serving skew

End state: for a sample of live requests, recomputing the features offline yields the same values, and a test fails when that stops being true.

## Workflow

1. **Log the exact vector the model received**, with request ID, timestamps, model version, and a flag for each defaulted value. Without this, every later step is guesswork.
2. **Split the gap into three parts** by scoring the logged requests offline:
   - logged vector through the offline model gives a different score: the *model or runtime* differs;
   - offline-built features differ from the logged vector: *feature* skew;
   - both match, but quality is poor: the *population* or the evaluation is at fault.
3. **Join logged against recomputed features** and rank them by mismatch rate:

   ```sql
   SELECT s.name,
          avg(CASE WHEN s.value IS DISTINCT FROM o.value THEN 1.0 ELSE 0 END) AS mismatch,
          avg(CASE WHEN s.is_default THEN 1.0 ELSE 0 END)                    AS defaulted
   FROM served_features s
   JOIN offline_features o USING (request_id, name)
   GROUP BY s.name
   ORDER BY mismatch DESC;
   ```

   Use a relative tolerance for floating-point features instead of strict equality.
4. **Fix by removing the second implementation**, using the strongest option you can afford from the table.
5. **Add a parity test to CI**: 500 stored raw inputs run through both paths, compared value by value.
6. **Keep checking in production** on a daily sample. Parity decays with each new release of either side.

## Decisions

| Option | Suits | Cost |
|---|---|---|
| Train on logged serving features | Features already served online | New features must be logged for weeks before use |
| Transform stored inside the model artefact | Scaling, encoding, vocabulary | None; do this always |
| One library called from both sides | Same language on both sides | Batch speed may suffer |
| Feature platform with point-in-time joins | Many models sharing aggregates | A system to operate |
| Two implementations plus a parity test | Different languages, few features | Permanent upkeep |

## Where the values diverge

- **Freshness.** Training sees the day's completed aggregate, while serving reads one that is six hours old. Simulate the real delay in the training join.
- **Window edges.** "Last 7 days" as calendar days in SQL and as 168 hours in code. Time zones do the same at midnight.
- **Nulls and defaults.** SQL `avg` skips nulls, application code may use 0. A timed-out lookup that returns 0 looks like a real zero to the model.
- **The current event.** Offline counts include the transaction being scored; online ones do not.
- **Text and images.** Unicode normalisation, lower-casing by locale, a different resize filter or JPEG decoder.
- **Column order.** An array without names is accepted in any order. Pass names or validate a schema hash at load.
- **Rounding types.** float64 offline and float32 online can fall on different sides of a tree split when a value equals the threshold.

## Pitfalls

- Comparing *distributions* only. Two features may have the same histogram while the values are matched to the wrong customers. Join by request.
- Patching the service to imitate a training bug. Fix the definition, retrain, and release both together.
- Evaluating the logged-features fix on the old test set, which still contains the skewed values.

## Verify

- Mismatch is below 0.1% for each feature, and the remaining differences have a written explanation.
- Block the feature store in a test environment: the default flag rises, an alert fires, and the fallback score is used.
- The metric computed from live predictions on matured labels lies within the interval of the offline estimate.

## References

- [Google: Rules of Machine Learning, training-serving skew](https://developers.google.com/machine-learning/guides/rules-of-ml#training-serving_skew)
- [Google: production ML systems, monitoring pipelines](https://developers.google.com/machine-learning/crash-course/production-ml-systems/monitoring)
- [Polyzotis et al.: Data validation for machine learning](https://research.google/pubs/data-validation-for-machine-learning/)
