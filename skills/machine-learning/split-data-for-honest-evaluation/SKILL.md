---
name: split-data-for-honest-evaluation
description: Choose train, validation and test splits that mimic deployment, using grouped, temporal, stratified or nested schemes with enough positives to measure. Use when rows share users, patients or sessions, when data has time order, when cross-validation and production disagree, or when a small test set gives jumpy scores. Not for hunting leaking features; see prevent-data-leakage.
license: MIT
metadata:
  subcategory: data
  technologies: scikit-learn
  stage: design
  level: mid
  environment: any
  tools: python, scikit-learn
  outputs: split manifest, split assertions, evaluation protocol
  related: prevent-data-leakage, compare-models-statistically, choose-ml-evaluation-metrics, build-time-series-forecasts, tune-hyperparameters-efficiently
  version: '1.0'
  provenance: original
---

# Split data for honest evaluation

End state: a stored manifest of row IDs per split whose held-out part differs from training in the same way that production will.

## Workflow

1. **Say what is new in production.** New customers? The same customers next month? A new hospital? The split must hold out that thing. This one sentence decides everything below.
2. **Find the unit of independence.** Count distinct users, devices, documents and near-duplicate clusters. Effective sample size is closer to that count than to the number of rows.
3. **Pick the splitter** from the table.
4. **Size the test set by positives, not by percentage.** For a recall near 80%, 100 independent positives give about plus or minus 8 points at 95%; 400 give about 4. If you cannot afford that, use repeated grouped cross-validation and say so.
5. **Write the manifest** (`row_id`, `group_id`, `split`, dataset version) and load splits from it everywhere. Assign by a salted hash of the group ID, so new rows of a known group stay on their original side.
6. **Seal the test set.** Log each use. After it has driven several decisions it is a validation set and needs replacing.

## Decisions

| Deployment looks like | Splitter |
|---|---|
| Unseen entities | `GroupKFold`, or `StratifiedGroupKFold` when positives are rare |
| Same entities, later | Time cut-off with a gap |
| Unseen entities, later | Both: test on groups first seen after the cut-off |
| New sites or devices | Leave one site out; report each site |
| Independent rows, stable process | `StratifiedKFold` |
| Tuning and reporting on the same small data | Nested cross-validation |

For time splits, set the gap to label window plus feature lag. With `TimeSeriesSplit(gap=...)` the gap counts rows, not days, so for panel data with many rows per date build the folds from dates yourself.

## Pitfalls

- **Stratifying cannot fix grouping.** A stratified random split over 40 scans per patient still tests on patients seen in training, and the model learns to recognise the patient.
- **`KFold` does not shuffle by default.** On a file sorted by class, folds can lack a class entirely. `shuffle=True` on time-ordered data creates the opposite problem.
- **`StratifiedGroupKFold` is best effort.** One large group can hold most positives. Print positives per fold before trusting the average.
- **The standard error across folds is too small**, because training sets overlap. Do not run a plain t-test on fold scores.
- **A rebalanced test set** changes precision, average precision and calibration. Resample training only.
- **The final refit on all data** has no honest score of its own. Report the protocol's estimate, not a rescoring on training rows.

## Verify

```python
overlap = set(train["group_id"]) & set(test["group_id"])
assert not overlap, f"{len(overlap)} groups on both sides"
assert train["label_end"].max() < test["predict_at"].min()
print(test.groupby("fold")["y"].agg(["size", "sum", "mean"]))
```

- Train a classifier to tell train rows from test rows. AUC near 0.5 is expected for a random split; a high value for a time split shows which features drift.
- Compare the previous model's offline estimate with what production later measured. A steady gap in one direction means the split still flatters.

## References

- [scikit-learn: cross-validation iterators](https://scikit-learn.org/stable/modules/cross_validation.html#cross-validation-iterators)
- [scikit-learn: nested versus non-nested cross-validation](https://scikit-learn.org/stable/auto_examples/model_selection/plot_nested_cross_validation_iris.html)
- [Bengio and Grandvalet: No unbiased estimator of the variance of k-fold cross-validation](https://www.jmlr.org/papers/v5/grandvalet04a.html)
