---
name: explain-models-with-shap
description: Produce and sanity-check SHAP explanations with a deliberate background, output scale and treatment of correlated features. Use when stakeholders ask why a score is high, when SHAP values have an unexpected shape or do not add up, when importance contradicts domain knowledge, or when explanations are about to be shown to customers. Not for finding failing segments; see analyze-model-errors-by-slice.
license: MIT
metadata:
  subcategory: evaluation
  technologies: shap, xgboost, lightgbm
  stage: debug
  level: mid
  environment: any
  tools: python, shap
  outputs: global importance plot, local explanations, stated background and scale
  related: analyze-model-errors-by-slice, engineer-tabular-features, train-gradient-boosted-trees, prevent-data-leakage, choose-ml-evaluation-metrics
  version: '1.0'
  provenance: original
---

# Explain models with SHAP

End state: explanations that state "compared with whom" and "in which units", add up to the model's output, and are not presented as causes.

## Workflow

1. **Write the question first**: "Why is this applicant's score higher than that of a typical *approved* applicant?" The comparison group is the background dataset.
2. **Pick the explainer**: `TreeExplainer` for boosters and forests (exact and fast), `LinearExplainer` for linear models, a permutation or partition explainer for anything else.
3. **Pick the scale.** Boosters are explained in log-odds by default. For probabilities, supply a background and ask for them:

   ```python
   import numpy as np
   import shap

   background = shap.utils.sample(X_train, 200, random_state=0)
   explainer = shap.TreeExplainer(model, background, model_output="probability")
   ex = explainer(X_explain)
   total = ex.values.sum(axis=1) + ex.base_values
   assert np.allclose(total, model.predict_proba(X_explain)[:, 1], atol=1e-3)
   ```

4. **Look at the beeswarm, then dependence plots** for the top features. A direction that contradicts domain knowledge is either a finding or a leak.
5. **Cross-check with a different method**: permutation importance on held-out data. A feature high in SHAP but useless in permutation is one the model uses without benefit, typically through overfitting.
6. **Explain groups, not columns**, when features are correlated or one-hot encoded: add up the values of the group's members.

## Decisions

| `feature_perturbation` | Answers | Cost |
|---|---|---|
| `interventional` (used when a background is given) | What the *model* does if inputs are replaced independently | Linear in background size; 100-1,000 rows |
| `tree_path_dependent` (used without a background) | Follows training counts in the trees, so correlated features share credit | No background, raw output only |

Neither describes what happens in the *world* if the applicant changes their income.

## Pitfalls

- **Different shapes by library.** For a binary problem, a scikit-learn random forest gives `(rows, features, 2)`, while XGBoost and LightGBM give `(rows, features)`. Indexing by habit explains the wrong class.
- **Local values cannot be converted by applying a sigmoid** to each one. Log-odds contributions add; probability contributions must be computed as such.
- **Correlated twins split credit** arbitrarily, so "income does not matter" may mean that postcode took its share.
- **A background of all zeros or the mean row** compares against someone who does not exist.
- **Global importance is a mean of absolute values.** A feature decisive for 1% of cases ranks low; look at the maximum as well.
- **Turning off `check_additivity`** to silence an error hides a mismatch in preprocessing or model version. Investigate it.
- **Adverse-action or automated-decision notices** have legal requirements that vary by jurisdiction. A SHAP ranking is an input to them; have counsel approve the mapping from features to reasons.

## Verify

- Additivity holds on the rows explained, in the scale shown.
- Add a random column and retrain: it lands at the bottom. Anything below it is not worth discussing.
- Repeat with three background samples: the top five features and their signs remain the same for the cases you present.
- Swap the feature named as decisive to its background value: the score moves in the stated direction.

## References

- [SHAP: TreeExplainer API](https://shap.readthedocs.io/en/latest/generated/shap.TreeExplainer.html)
- [SHAP: be careful when interpreting predictive models in search of causal insights](https://shap.readthedocs.io/en/latest/example_notebooks/overviews/Be%20careful%20when%20interpreting%20predictive%20models%20in%20search%20of%20causal%20insights.html)
- [Lundberg et al.: From local explanations to global understanding with explainable AI for trees](https://doi.org/10.1038/s42256-019-0138-9)
