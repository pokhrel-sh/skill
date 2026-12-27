---
name: cluster-and-validate-segments
description: Cluster customers, documents or events and test whether the groups are real, stable and useful, against a no-structure null. Use when choosing k, when k-means segments change on every run, when silhouette is low but stakeholders want personas, or when one cluster swallows everything. Not for making 2-D maps; see reduce-dimensionality-meaningfully.
license: MIT
metadata:
  subcategory: modeling
  technologies: scikit-learn
  stage: implement
  level: mid
  environment: any
  tools: python, scikit-learn
  outputs: segment definitions, stability report, assignment rule for new rows
  related: reduce-dimensionality-meaningfully, detect-anomalies-without-labels, engineer-tabular-features, analyze-spatial-clusters-and-statistics
  version: '1.0'
  provenance: original
---

# Cluster and validate segments

End state: segments that reappear on resampled data, beat a null without structure, differ on something not used to build them, and can be assigned to a new row.

## Workflow

1. **Ask what each segment would get** that another would not. If there are three possible treatments, eight segments is a presentation, not a tool. When the goal is a known outcome, use a supervised model instead.
2. **Choose variables by purpose** and hold some back (later spend, retention) for validation.
3. **Decide the scale deliberately.** Scaling *is* the weighting. Log heavy-tailed amounts first, then standardise; otherwise one skewed column defines every cluster. Drop near-duplicates, which count twice.
4. **Run a null test.** Permute each column independently and cluster that too. If the real data's silhouette or inertia drop is no better, there are no groups, only a cloud that has been cut up.
5. **Measure stability.** Refit on 50 bootstrap samples, assign the full data, and compute the adjusted Rand index between pairs. Also track each cluster's best Jaccard match: below about 0.6 it is not dependable, above 0.75 it generally is.
6. **Pick the smallest k that is stable and useful**, and describe each cluster by its difference from the overall mean, not by its own mean.
7. **Freeze the assignment rule**: saved scaler and centroids, or a shallow tree fitted to the labels.

## Decisions

| Shape of the data | Method |
|---|---|
| Compact groups of similar size | k-means with `n_init` of 10 or more |
| Elongated or overlapping, soft membership wanted | Gaussian mixture; choose by BIC |
| Unknown number, noise expected | HDBSCAN; tune `min_cluster_size` as the smallest useful segment |
| Mixed categorical and numeric | Gower distance with average linkage, on a sample |
| Continuum confirmed by the null test | Quantile bands on two named variables |

## Pitfalls

- **k-means always returns k clusters**, on uniform noise as well. A tidy chart of the result proves nothing.
- **Silhouette prefers round blobs**, so it marks correct crescent-shaped or nested clusters as bad. Use it to compare k within one method, not between methods.
- **`n_init="auto"` runs k-means++ once** in scikit-learn, so results vary between seeds more than on older versions. Set it explicitly.
- **HDBSCAN labels noise -1.** Averaging or plotting it as a segment misleads. A noise share above a third suggests poor scaling or too many dimensions.
- **Testing differences on the clustering variables** gives tiny p-values by construction. Only held-back variables count as evidence.
- **Relabelling between runs.** Cluster 2 today is cluster 4 tomorrow. Match by overlap (Hungarian assignment) before reporting any migration.

## Verify

- Median pairwise adjusted Rand index over bootstraps is reported next to the same figure for the permuted null.
- Segments differ on a held-back outcome with a useful effect size, not only a p-value.
- Assign last quarter's rows with the frozen rule: sizes and profiles remain close.
- Someone who did not build them can name each segment from five random members.

## References

- [scikit-learn: clustering and its evaluation](https://scikit-learn.org/stable/modules/clustering.html#clustering-performance-evaluation)
- [Hennig: Cluster-wise assessment of cluster stability](https://doi.org/10.1016/j.csda.2006.11.025)
- [Tibshirani et al.: the gap statistic](https://doi.org/10.1111/1467-9868.00293)
