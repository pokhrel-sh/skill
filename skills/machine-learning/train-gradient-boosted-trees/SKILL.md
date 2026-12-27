---
name: train-gradient-boosted-trees
description: Train and tune LightGBM, XGBoost or CatBoost with correct early stopping, categorical handling, regularisation order and a reproducible final fit. Use when building a tabular model, when a booster overfits, when bagging settings seem to do nothing, or when inference fails with "Found a category not in the training set". Not for generic search strategy; see tune-hyperparameters-efficiently.
license: MIT
metadata:
  subcategory: modeling
  technologies: lightgbm, xgboost, catboost
  stage: implement
  level: mid
  environment: any
  tools: python
  outputs: trained booster, tuning record, saved model with encoder
  related: engineer-tabular-features, tune-hyperparameters-efficiently, calibrate-predicted-probabilities, explain-models-with-shap, handle-class-imbalance
  version: '1.0'
  provenance: original
---

# Train gradient boosted trees

End state: a booster whose tree count came from held-out folds, whose settings beat the defaults by more than fold noise, and which loads and scores identically in the serving process.

## Workflow

1. **Fit the defaults with early stopping** on grouped or time-based folds. This is the reference for all tuning.
2. **Fix a learning rate** (start at 0.05), set a high round limit and let early stopping choose the count. Do not search `n_estimators`.
3. **Tune in this order**, since each has less effect than the last: tree complexity (`num_leaves` with `min_child_samples`, or `max_depth` with `min_child_weight`); row and column sampling; L1 and L2; then a lower learning rate at the end.
4. **Average the best iteration across folds** and refit on all training data with that count, scaled up slightly because the full set is larger. There is no held-out fold left to stop on.
5. **Save the native model format and the category mapping together.** Pickles tie you to library versions.

```python
import lightgbm as lgb

model = lgb.LGBMClassifier(
    n_estimators=5000, learning_rate=0.05, num_leaves=63, min_child_samples=100,
    subsample=0.8, subsample_freq=1, colsample_bytree=0.8, random_state=7,
)
model.fit(
    X_tr, y_tr, eval_set=[(X_va, y_va)], eval_metric="binary_logloss",
    callbacks=[lgb.early_stopping(100), lgb.log_evaluation(200)],
)
```

## Decisions

| Situation | Start with |
|---|---|
| Large data, quick iteration | LightGBM |
| Many high-cardinality categories, little tuning time | CatBoost; its ordered statistics limit target leakage |
| Monotonic or custom objectives, GPU, distributed | XGBoost |
| Under about 1,000 rows | Compare against regularised linear first |
| Known direction of effect (price, risk) | Monotone constraints; the small score loss buys stability |

## Pitfalls

- **`subsample` in LightGBM is ignored unless `subsample_freq` is above 0**, and the default is 0. The model comes out bit-identical.
- **`max_depth` alone does not control LightGBM.** It grows leaf-wise, so keep `num_leaves` well below `2^max_depth`; its guide suggests 70-80 rather than 127 at depth 7.
- **Early stopping watches a specific metric.** XGBoost uses the *last* metric on the *last* `eval_set` entry. LightGBM stops when any metric stalls unless `first_metric_only=True`.
- **XGBoost keeps the extra trees.** The scikit-learn wrapper predicts with `best_iteration`, but another runtime loading the file may use all of them. Discard them with `EarlyStopping(rounds=100, save_best=True)`.
- **Unseen categories.** Recent XGBoost raises at predict time; LightGBM treats them as missing and says nothing. Map rare levels to a shared bucket during training and monitor its share.
- **The early-stopping fold is optimistic.** Its best score is a maximum over rounds, so report another set.
- **Different thread counts can change LightGBM results.** For exact repeats set `deterministic=true` with `force_row_wise=true` and a fixed `num_threads`.

## Verify

- `best_iteration` is below the round limit in all folds. If it hits the limit, training was cut short.
- The train-to-validation gap in log loss narrows after step 3, and validation improves in most folds, not only on average.
- Load the saved model in a clean process and compare raw scores on 1,000 rows, including nulls and a new category.

## References

- [LightGBM: parameters tuning](https://lightgbm.readthedocs.io/en/stable/Parameters-Tuning.html)
- [XGBoost: Python package, early stopping](https://xgboost.readthedocs.io/en/stable/python/python_intro.html#early-stopping)
- [XGBoost: categorical data](https://xgboost.readthedocs.io/en/stable/tutorials/categorical.html)
- [CatBoost: unbiased boosting with categorical features](https://arxiv.org/abs/1706.09516)
