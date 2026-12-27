---
name: track-ml-experiments
description: Set up experiment tracking that lets any reported number be traced and re-run, with run identity, data versions, comparable metrics and honest records of failures. Use when nobody can reproduce last month's best model, when run names are the only documentation, when dashboards compare runs on different data, or when MLflow rejects a changed parameter. Not for promotion and deployment; see build-ml-pipelines-and-registries.
license: MIT
metadata:
  subcategory: production
  technologies: mlflow
  stage: operate
  level: mid
  environment: any
  tools: python, mlflow, git
  outputs: tracking conventions, run template, reproduction check
  related: build-ml-pipelines-and-registries, tune-hyperparameters-efficiently, compare-models-statistically, make-scientific-code-reproducible, structure-pytorch-training-code
  version: '1.0'
  provenance: original
---

# Track ML experiments

End state: from a number in a slide, a colleague reaches the commit, data snapshot, configuration and command in under a minute, and can re-run it.

## Workflow

1. **Define the identity of a run**: commit, uncommitted diff, resolved configuration, data snapshot ID, split manifest hash, environment lock hash, seed. If two runs share these, their results should agree within noise.
2. **Capture it automatically at start-up**, in one helper that all entry points call. Anything typed by hand will be missing on the run that matters.

   ```python
   import subprocess
   import mlflow

   def start(cfg, data_id, split_hash):
       git = lambda *a: subprocess.run(["git", *a], capture_output=True, text=True, check=True).stdout
       run = mlflow.start_run(run_name=cfg["name"], log_system_metrics=True)
       mlflow.log_params(flatten(cfg))
       mlflow.set_tags({"commit": git("rev-parse", "HEAD").strip(), "data": data_id, "split": split_hash})
       mlflow.log_text(git("diff", "HEAD"), "uncommitted.patch")
       return run
   ```

3. **Log the resolved configuration**, after defaults and command-line overrides have been merged, not the file you started from.
4. **Log per-example predictions** on the evaluation set as an artefact. They allow later slicing and paired tests without retraining, and are usually small.
5. **Write the question into the run** before it starts ("does removing feature group C hurt?") and the answer afterwards.
6. **Group sweeps** under a parent run, and mark the one run that is quoted elsewhere.
7. **Set retention**: keep metrics and configurations for ever, and expire checkpoints that are neither tagged nor registered.

## Naming what you log

| Kind | Put it in |
|---|---|
| Set before the run, never changes | Parameter |
| Changes over steps | Metric with an explicit `step` |
| Used for searching or status | Tag |
| Tables, plots, predictions, the patch | Artefact |

## Pitfalls

- **MLflow parameters are write-once.** Logging a different value under the same key in a run raises "Changing param values is not allowed". On resume, reuse the run ID and log only new keys.
- **The default store is a local SQLite file, `mlflow.db`, in current MLflow**, with artefacts in `./mlruns`; older versions used files only. Two people without `MLFLOW_TRACKING_URI` set have two separate histories.
- **Same metric name, different definition.** `f1` macro on v1 data and `f1` binary on v2 share a chart. Encode the evaluation: `test_v2/f1_macro`.
- **Only successful runs are kept.** Record crashed and abandoned ones with a reason. Their number also matters for judging how lucky the winner was.
- **Secrets inside configurations** go straight to a shared server. Filter keys before `log_params`.
- **Best-step reporting.** The maximum over a noisy curve is optimistic; log the metric at the step chosen by the validation rule.
- **Notebook runs** have a commit that does not describe the executed cells. Export the notebook as an artefact, or forbid quoting such runs.

## Verify

- Each month pick one quoted run at random and reproduce it from the tracking record alone, on another machine. The metric falls within the seed spread.
- Query for runs lacking `commit`, `data` or `split`: zero this week.
- `uncommitted.patch` is empty for all registered models.

## References

- [MLflow: tracking](https://mlflow.org/docs/latest/ml/tracking/)
- [MLflow: tracking server and backend stores](https://mlflow.org/docs/latest/self-hosting/architecture/backend-store/)
- [Pineau et al.: Improving reproducibility in machine learning research](https://arxiv.org/abs/2003.12206)
