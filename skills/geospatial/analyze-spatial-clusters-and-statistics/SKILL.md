---
name: analyze-spatial-clusters-and-statistics
description: Test for spatial clustering and hot spots with Moran's I, LISA, Getis-Ord and density clustering without calling noise a pattern. Use when a heatmap only mirrors population, dozens of LISA areas are "significant", DBSCAN on lat/lon finds odd blobs, or regression residuals still show a map pattern. Not for non-spatial segmentation; see cluster-and-validate-segments.
license: MIT
metadata:
  subcategory: analysis
  technologies: pysal, esda, libpysal, scikit-learn, geopandas
  stage: implement
  level: senior
  environment: any
  tools: python
  outputs: weights definition, cluster map with corrected significance, sensitivity table
  related: cluster-and-validate-segments, compute-distances-and-areas-correctly, index-locations-with-h3-or-s2, design-map-styles-and-cartography, compare-models-statistically
  version: '1.0'
  provenance: original
---

# Analyze spatial clusters and statistics

End state: the claim "this place is a cluster" comes with a null model, a neighbour definition, a multiple-testing correction and a check that it survives other reasonable choices.

## Decisions

| Question | Method |
|---|---|
| Do similar values lie near each other at all? | Global Moran's I |
| Where are high-high and low-low areas and outliers? | Local Moran (LISA) |
| Where do high values concentrate? | Getis-Ord Gi* |
| Are points clustered beyond the population at risk? | Relative density, or Ripley's K against a control pattern |
| Group points into events or sites | HDBSCAN, or DBSCAN when one distance has meaning |

## Workflow

1. **Turn counts into rates** with the right denominator: residents for burglary, footfall for pickpocketing. Smooth small denominators with empirical Bayes, because the highest and lowest raw rates are nearly always the smallest areas.
2. **Define neighbours from the process**, not from the default. Contiguity suits areas; k-nearest suits uneven points. Look at islands before computing.
3. **Test globally, then locally**, with permutations and correction:

   ```python
   import esda
   from libpysal.graph import Graph

   w = Graph.build_contiguity(gdf, rook=False).transform("r")
   print(w.isolates)
   print(esda.Moran(gdf["rate"], w, permutations=9999).p_sim)

   lisa = esda.Moran_Local(gdf["rate"], w, permutations=9999, seed=42, alternative="two-sided")
   cutoff = esda.fdr(lisa.p_sim, 0.05)
   gdf["cluster"] = [q if p <= cutoff else 0 for q, p in zip(lisa.q, lisa.p_sim)]
   ```

   Quadrants are 1 high-high, 2 low-high, 3 low-low and 4 high-low.
4. **Repeat with two other neighbour definitions** and another area size. Report only clusters that remain.
5. **Then model.** Residual autocorrelation in a regression means standard errors are too small; add missing covariates or use a spatial lag or error model.

## Pitfalls

- **Uncorrected LISA maps show clusters in random data.** With 100 areas about five pass 0.05 by chance, and they sit next to each other because neighbours share values, so they look convincing.
- **The default `p_sim` of `Moran_Local` is one-sided** ("directed"). Published maps with pseudo-p below 0.05 are then really at about 0.10. State the alternative you used.
- **99 permutations cannot give a p-value under 0.01**, so false-discovery correction rejects everything. Use at least 9,999 for hundreds of areas.
- **DBSCAN in degrees** stretches clusters east to west away from the equator. Project first, or use `metric="haversine"` with radians, latitude first, and `eps` divided by the Earth's radius.
- **Results change with boundaries.** The same points grouped by district or by grid give different hot spots (the modifiable areal unit problem). Points should be analysed as points where possible.
- **Geocoding piles** at city centroids and police stations are the strongest "clusters" in many datasets. Count exact duplicate coordinates first.
- **Heatmap radius in pixels** changes meaning with each zoom. Fix the bandwidth in metres for any statement about places.
- **Ordinary cross-validation is optimistic** with spatial data. Use spatial blocks.

## Verify

- Shuffle the values over the areas and rerun everything; the corrected map should be empty in most runs.
- Plant one artificial cluster in shuffled data and confirm that it is found, which shows the test has power.
- Compare hot spots from two separate periods. Those that do not repeat are weak grounds for investment.

## References

- [esda: Moran_Local](https://pysal.org/esda/stable/generated/esda.Moran_Local.html)
- [Geographic Data Science with Python: local autocorrelation](https://geographicdata.science/book/notebooks/07_local_autocorrelation.html)
- [scikit-learn: DBSCAN](https://scikit-learn.org/stable/modules/generated/sklearn.cluster.DBSCAN.html)
