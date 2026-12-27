---
name: reduce-dimensionality-meaningfully
description: Choose and check PCA, supervised projection, UMAP or t-SNE according to whether the output feeds a model, compression or a picture. Use when someone reads meaning into distances on a t-SNE plot, when PCA hides the signal, when embeddings need shrinking for storage, or when a UMAP changes with every run. Not for finding the groups themselves; see cluster-and-validate-segments.
license: MIT
metadata:
  subcategory: modeling
  technologies: scikit-learn, umap-learn
  stage: implement
  level: mid
  environment: any
  tools: python
  outputs: fitted reducer, retained-information report, annotated plot
  related: cluster-and-validate-segments, choose-embedding-models, tune-pgvector-indexes, engineer-tabular-features, ensure-numerical-stability
  version: '1.0'
  provenance: original
---

# Reduce dimensionality meaningfully

End state: a projection whose purpose is stated, whose loss is measured on that purpose, and whose plot carries no claim the method cannot support.

## Workflow

1. **Name the purpose**: speed or storage, input to a model, or a picture. They need different methods and different checks.
2. **Run PCA first, even for a picture.** The scree curve shows whether there is anything to compress. Fifty noisy columns with a flat curve have no low-dimensional structure for UMAP to reveal.
3. **Scale with intent.** Standardise columns with different units. Do not standardise when all share a unit and variance is itself the signal, as in spectra or pixel intensities.
4. **Fit on training rows only**, inside the pipeline.
5. **Choose the size by the downstream task**: sweep 8, 16, 32, 64, 128 components and plot the task metric. The "95% of variance" rule answers a different question.
6. **For a plot, make a panel**: three seeds by three neighbourhood sizes. Report only what survives in all nine.

## Decisions

| Purpose | Method | Check |
|---|---|---|
| Remove collinearity, speed up a linear model | PCA | Cross-validated score against the full input |
| Prediction from few rows and many columns | PLS, or a regularised model on everything | Nested cross-validation |
| Shrink embeddings for search | PCA or truncation, if the model was trained for truncation; then renormalise | Recall@k against full vectors |
| Sparse counts or TF-IDF | `TruncatedSVD`, since centring destroys sparsity | Task metric |
| Exploratory picture | UMAP or t-SNE on 30-50 principal components | `trustworthiness`, seed panel |

## Pitfalls

- **In t-SNE and UMAP, distance between islands, island size and density are not measurements.** Two far-apart islands may be neighbours in the original space. Test the claim there, with held-out classification or distances.
- **Low-variance directions can carry the label.** PCA never sees the target, so component 40 may be the useful one. Look at the correlation with the outcome before cutting.
- **scikit-learn's `TSNE` has no `transform`.** New points cannot be placed, which rules it out as a feature step. UMAP can transform, approximately.
- **`random_state` in UMAP forces a single thread** (it warns that `n_jobs` was overridden). Runs are either repeatable or parallel.
- **Colouring by the variable used to supervise the embedding** guarantees pretty separation.
- **Component signs flip** between fits and library versions. Align signs with a reference before comparing loadings.
- **`trustworthiness` detects false neighbours only.** Swap the two arguments to detect true neighbours that were torn apart.

```python
from sklearn.manifold import trustworthiness

false_neighbours = 1 - trustworthiness(X, Z, n_neighbors=15)
torn_neighbours = 1 - trustworthiness(Z, X, n_neighbors=15)
```

## Verify

- The downstream metric at the chosen size is within its confidence interval of the full-dimensional result.
- The same algorithm on column-permuted data yields a visibly different picture; if islands still appear, they are artefacts.
- Every figure caption lists method, neighbourhood size, seed, and "distances between groups are not interpretable".

## References

- [Wattenberg et al.: How to use t-SNE effectively](https://distill.pub/2016/misread-tsne/)
- [UMAP: using UMAP for clustering](https://umap-learn.readthedocs.io/en/latest/clustering.html)
- [scikit-learn: trustworthiness](https://scikit-learn.org/stable/modules/generated/sklearn.manifold.trustworthiness.html)
