---
name: analyze-model-errors-by-slice
description: Find where a model fails through manual error reading, planned slices, automatic slice search and interval-aware comparison, then turn findings into fixes and regression tests. Use when the average looks fine but one customer group complains, when a better aggregate score breaks a segment, or when the next improvement is unclear. Not for attributing individual predictions to features; see explain-models-with-shap.
license: MIT
metadata:
  subcategory: evaluation
  technologies: pandas, scikit-learn
  stage: debug
  level: mid
  environment: any
  tools: python
  outputs: error taxonomy with counts, slice table with intervals, slice regression tests
  related: explain-models-with-shap, choose-ml-evaluation-metrics, handle-missing-and-noisy-labels, compare-models-statistically, evaluate-vision-models
  version: '1.0'
  provenance: original
---

# Analyse model errors by slice

End state: a ranked list of failure causes with their share of total error, each linked to a fix, and slice thresholds that block a release.

## Workflow

1. **Read 100 random errors yourself** before computing anything. Write a short free-text cause for each, then group the notes. Ten to fifteen are often label errors, and that changes the plan.
2. **Quantify each cause** as share of errors, times the fraction you could plausibly fix. This gives the most the aggregate can gain from that work.
3. **Compute planned slices**: product segments, language, device, source, input length, time since last retraining, and label rarity.
4. **Attach size and interval to each slice.** Use a Wilson interval for proportions. Sort by *excess errors*, `n * (slice_error - overall_error)`, not by error rate; the latter ranks tiny slices first.
5. **Search for unplanned slices**: fit a depth-3 decision tree predicting "model was wrong" from metadata, with a minimum leaf of about 50. For images and text, cluster the embeddings of errors.
6. **Confirm on fresh data.** Slices found by searching are biased by selection. Re-measure them on a held-out half.
7. **Fix and lock in**: add data, a feature, a rule or a separate threshold, then add the slice to the release gate.

## From pattern to action

| Pattern | Likely fix |
|---|---|
| Slice bad in training as well | Missing feature, or capacity |
| Good in training, bad in test | More examples of this slice |
| Bad only recently | Drift; retrain, and look for an upstream change |
| Errors sit near the threshold | Separate threshold, or an abstain band |
| Two classes confused in both directions | Merge them, or clarify the labelling guideline |
| Humans disagree there too | Accept, and offer a "not sure" route |

## Pitfalls

- **Comparing precision or F1 across slices with different base rates.** Precision falls with prevalence for an equally good ranker. Compare recall and false-positive rate, or AUC, as well.
- **Forty slices at 95% give two false alarms.** Control the false-discovery rate, or require the effect to reappear in a second period.
- **Simpson's paradox.** A model can win in each slice and lose overall when the mix changes. Fix the mix before comparing time periods.
- **Slicing on a post-outcome field** such as "refunded" selects errors by construction.
- **A slice of 12 rows with 100% accuracy** has a lower 95% limit of roughly 76%. "No known problem" and "no evidence" are different entries.
- **Only looking at errors.** Sample correct predictions too, for right answers with wrong reasons.
- **Sensitive attributes** may be needed to find unequal performance, and are often restricted. Agree the lawful basis and access before joining them.

## Verify

- The causes add up: the counts in the taxonomy equal the total errors in the sample, with "unclear" as a category.
- After the fix, the targeted slice improves beyond its interval and no gated slice drops below its floor.
- A release with a deliberately damaged slice is refused by the gate.

## References

- [Google: Rules of Machine Learning, look for patterns in the measured errors](https://developers.google.com/machine-learning/guides/rules-of-ml)
- [Chung et al.: Automated data slicing for model validation](https://arxiv.org/abs/1807.06068)
- [Ribeiro et al.: Beyond accuracy, behavioral testing with CheckList](https://arxiv.org/abs/2005.04118)
