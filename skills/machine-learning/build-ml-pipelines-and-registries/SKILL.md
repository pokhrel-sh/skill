---
name: build-ml-pipelines-and-registries
description: Automate training, validation, registration, promotion and rollback of models as a versioned pipeline with gates, aliases and lineage. Use when models are deployed by copying files, when nobody knows which version is live, when retraining silently ships a worse model, or when code still relies on MLflow model stages. Not for logging exploratory runs; see track-ml-experiments.
license: MIT
metadata:
  subcategory: production
  technologies: mlflow, airflow, dagster
  stage: release
  level: senior
  environment: cloud
  tools: mlflow, ci, orchestrator
  outputs: training pipeline, promotion gate, registry conventions, rollback runbook
  related: track-ml-experiments, detect-model-and-data-drift, prevent-training-serving-skew, orchestrate-assets-with-dagster, implement-canary-analysis
  version: '1.0'
  provenance: original
---

# Build ML pipelines and registries

End state: each live prediction maps to a registered version with its data and code, no version goes live without passing a gate, and going back takes one command.

## Workflow

1. **Split the pipeline at artefacts, not at scripts**: snapshot data, validate data, build features, train, evaluate, register, promote. Each step reads immutable inputs and writes to a path containing the run ID, so any of them can be re-run alone.
2. **Fail on data before spending GPU time.** Check row count against the usual range, null rates, label rate, maximum event date and schema.
3. **Evaluate the candidate and the live model on the same fresh data**, in the same job. Yesterday's stored score of the live model belongs to another dataset.
4. **Register the entire predictor**: preprocessing, model, calibrator, threshold, signature and pinned dependencies as one version.
5. **Promote by moving an alias**, and let the server resolve it:

   ```python
   from mlflow import MlflowClient

   client = MlflowClient()
   previous = client.get_model_version_by_alias("churn", "champion").version
   client.set_registered_model_alias("churn", "previous", previous)
   client.set_registered_model_alias("churn", "champion", candidate_version)
   ```

   Consumers load `models:/churn@champion`.
6. **Roll out in steps**: shadow, small share, full. The registry says what *should* be live; the serving metrics say what *is*. Log the version with every prediction.
7. **Practise the way back** before the first automatic promotion.

## Promotion gate

| Check | Blocks when |
|---|---|
| Against the live model, same data | The interval's lower end is below the allowed loss |
| Named slices | Any falls under its floor |
| Prediction distribution | Mean score or positive rate shifts beyond the agreed band, unexplained |
| Contract | Signature differs from what callers send |
| Operations | Latency, memory or artefact size exceeds the budget |
| Golden requests | Any stored input yields an invalid or wildly different output |

A person approves the first few promotions, and any that change features. Routine retraining can become automatic once the gate has caught a real fault.

## Pitfalls

- **MLflow stages (`Staging`, `Production`) are deprecated since 2.9.** Use aliases and tags; `transition_model_version_stage` will go in a future major release.
- **An alias is resolved when loading.** Running servers keep the old model until they reload. Poll the version, or tie promotion to a rollout, and alert when replicas report different versions.
- **Rolling back the model but not the features.** If the new version came with a changed feature definition, the old one receives inputs it never saw. Version the features and retain the old ones for a while.
- **Retries that register twice.** Tag the version with the pipeline run ID and check for it first.
- **Pickled models execute code on load.** Restrict who can write to the registry, and prefer safer formats where available.
- **The gate itself decays.** A fixed test set ages; refresh it on a schedule and re-score both models at the change.

## Verify

- Feed in deliberately broken data (label column shuffled): the run stops at the gate, and the alias has not moved.
- Time a rollback in production conditions, from decision to all replicas serving `previous`.
- Pick a logged prediction from last month and trace it back to its version, training snapshot and commit.

## Rollback

Point `champion` at the version stored under `previous`, reload the servers, and confirm through the version logged with live predictions. Keep at least the last three versions, along with their feature definitions, loadable.

## References

- [MLflow: model registry](https://mlflow.org/docs/latest/ml/model-registry/)
- [Google Cloud: MLOps, continuous delivery and automation pipelines](https://docs.cloud.google.com/architecture/mlops-continuous-delivery-and-automation-pipelines-in-machine-learning)
- [Breck et al.: The ML test score](https://research.google/pubs/the-ml-test-score-a-rubric-for-ml-production-readiness-and-technical-debt-reduction/)
