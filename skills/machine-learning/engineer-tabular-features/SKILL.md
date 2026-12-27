---
name: engineer-tabular-features
description: Design encodings, aggregates, ratios and time-aware features for tabular models and prove each group helps by ablation. Use when a booster or linear model has plateaued, when a column has thousands of categories, when dates, counts or money need encoding, or when a feature set has grown to hundreds of unowned columns. Not for leak investigations; see prevent-data-leakage.
license: MIT
metadata:
  subcategory: data
  technologies: scikit-learn, pandas, lightgbm
  stage: implement
  level: mid
  environment: any
  tools: python, sql client
  outputs: feature pipeline, ablation table, feature dictionary
  related: prevent-data-leakage, train-gradient-boosted-trees, prevent-training-serving-skew, handle-missing-and-noisy-labels, explain-models-with-shap
  version: '1.0'
  provenance: original
---

# Engineer tabular features

End state: a versioned pipeline of features, each with a source, an as-of rule and a measured contribution, and nothing kept "just in case".

## Workflow

1. **Match the work to the model.** Trees ignore monotonic transforms, so logs and scaling change nothing for a booster's splits. They do matter for linear models, networks, distances and a skewed *target*.
2. **Give trees what axis-aligned splits cannot express cheaply**: ratios (`amount / customer_median`), differences between dates, and rank within a group.
3. **Read the residuals.** Sort the worst errors, look at 50, and name the information a human would use. Build that before trying automated feature generation.
4. **Add features in groups** (recency, frequency, peer comparison, text) and run leave-one-group-out ablation on fixed folds. Keep a group if the gain exceeds fold noise *and* repays its serving cost.
5. **Compute windows as of prediction time**: `rolling(...).shift(1)` in pandas, or `ROWS BETWEEN n PRECEDING AND 1 PRECEDING` in SQL. The default window frame includes the current row.
6. **Write the dictionary**: name, definition, source, freshness, null meaning, owner.

## Decisions

| Column | Encoding to start with |
|---|---|
| Under about 15 levels | One-hot for linear models; native categorical for boosters |
| Hundreds to thousands of levels | Cross-fitted `TargetEncoder`, plus the level's row count |
| Mostly unique identifiers | Drop the ID; use aggregates of the entity's history |
| Hour, weekday | Integer for trees; sine and cosine pair for linear models |
| Money, counts | Log or quantile for linear models; raw for trees |
| Missing for a reason | Keep the null for boosters; add an indicator for the rest |

## Pitfalls

- **Random folds inside a target encoder leak when rows are grouped or ordered.** From scikit-learn 1.9, `TargetEncoder(cv=...)` accepts a splitter or an iterable of folds that covers each row once; its `shuffle` and `random_state` arguments are deprecated. On older versions encode manually per fold.
- **Encoding without a count feature.** A mean from 3 rows looks the same as one from 30,000. Smoothing helps, and the count lets the model discount it.
- **Integer codes for unordered categories** imply an order. Trees cope by burning splits; linear models cannot.
- **`get_dummies` at inference** yields different columns for a small batch. Use `OneHotEncoder(handle_unknown="infrequent_if_exist", min_frequency=20)`, fitted once.
- **Impurity importance favours high-cardinality columns**, including random ones. Add a random column and distrust anything ranked below it, or use permutation importance on held-out data.
- **Correlated twins split their importance.** Dropping both because each looks weak removes a real signal. Cluster them and permute as a block.
- **Trees do not extrapolate.** With a trending target, predict the ratio or difference to a recent level.

## Verify

- The ablation table shows the mean change and its fold-to-fold spread, on one manifest of splits.
- Running the pipeline on one row gives the same values as running it on the full batch.
- Feature values for an old timestamp do not change when newer source rows are appended.

## References

- [scikit-learn: target encoder](https://scikit-learn.org/stable/modules/preprocessing.html#target-encoder)
- [scikit-learn: permutation importance with multicollinear features](https://scikit-learn.org/stable/auto_examples/inspection/plot_permutation_importance_multicollinear.html)
- [LightGBM: advanced topics, categorical features](https://lightgbm.readthedocs.io/en/stable/Advanced-Topics.html#categorical-feature-support)
