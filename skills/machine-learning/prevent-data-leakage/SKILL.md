---
name: prevent-data-leakage
description: Find and remove target, temporal, group and preprocessing leakage that inflates offline scores. Use when a model scores suspiciously well, one feature dominates importance, offline metrics collapse in production, or preprocessing ran before the split. Covers point-in-time joins, pipeline fitting and leak probes. Not for choosing the split scheme itself; see split-data-for-honest-evaluation.
license: MIT
metadata:
  subcategory: data
  technologies: scikit-learn, pandas, sql
  stage: debug
  level: mid
  environment: any
  tools: python, sql client
  outputs: leak audit, point-in-time feature query, clean pipeline, corrected score
  related: split-data-for-honest-evaluation, prevent-training-serving-skew, engineer-tabular-features, establish-ml-baselines
  version: '1.0'
  provenance: original
---

# Prevent data leakage

End state: every feature value is provably available at prediction time, nothing learned from validation rows reaches training, and the score survives both checks.

## Workflow

1. **Rank features by single-column score.** Fit a depth-3 tree on each feature alone. One column that nearly matches the full model is a leak until proven otherwise.
2. **Ask of each suspect "when was this written?"** Look for columns filled in by the outcome: `closed_at`, `refund_amount`, a status, a null pattern, a free-text note. An ID can leak too, if IDs were assigned per batch or per class.
3. **Rebuild features with an as-of join** on *arrival* time, not event time. An event dated Monday that landed on Wednesday was not usable on Tuesday.

   ```sql
   SELECT l.entity_id, l.predict_at, f.balance
   FROM labels l
   LEFT JOIN LATERAL (
     SELECT balance FROM balance_history h
     WHERE h.entity_id = l.entity_id AND h.ingested_at < l.predict_at
     ORDER BY h.event_at DESC, h.ingested_at DESC LIMIT 1
   ) f ON true;
   ```

4. **Move every fitted step inside the pipeline**: imputation, scaling, target encoding, feature selection, resampling, vocabulary, PCA. Then cross-validate the whole object.
5. **Hunt duplicates across the split.** Hash normalised rows; for text and images use near-duplicate hashing. Drop or group matches.
6. **Re-score and expect a fall.** Record the old and new figures, with the cause, beside the experiment.

## Which leak is it

| Symptom | Likely cause |
|---|---|
| Near-perfect score, one dominant feature | Post-outcome column |
| Good on a random split, poor on a time split | Future information or entity overlap |
| Cross-validation far above the untouched test set | Selection or encoding fitted before folding |
| Offline good, online poor from the first day | As-of join on event time, or serving skew |
| Score barely falls when training labels are shuffled | Duplicates, or the target sits inside the features |

## Pitfalls

- **Feature selection on the full table is the classic one.** With thousands of noise columns it alone can yield a strong cross-validated score on random labels.
- **`TargetEncoder.fit(X, y).transform(X)` differs from `fit_transform(X, y)`.** Only the second cross-fits. Calling the pair by hand puts each row's own label in its feature.
- **SMOTE before splitting** places interpolated copies of validation neighbours into training.
- **Current-state dimension tables.** Joining today's customer tier to a label from last year leaks everything that happened since. Use history tables or snapshots.
- **Aggregates over the whole period**, such as a customer's lifetime mean, include post-label events even when the row itself is old.
- **Early stopping on the test fold**, then reporting that fold.

## Verify

- Fit the full pipeline on permuted labels: cross-validated AUC lands within noise of 0.5.
- Recompute features for 100 past predictions using only data ingested before each timestamp, and diff against the training table. Mismatches are zero.
- Truncate all source tables at date T, rebuild features for rows before T, and confirm nothing changed.

## References

- [scikit-learn: common pitfalls, data leakage](https://scikit-learn.org/stable/common_pitfalls.html#data-leakage)
- [Kapoor and Narayanan: Leakage and the reproducibility crisis in ML-based science](https://doi.org/10.1016/j.patter.2023.100804)
- [scikit-learn: TargetEncoder cross fitting](https://scikit-learn.org/stable/modules/preprocessing.html#target-encoder)
