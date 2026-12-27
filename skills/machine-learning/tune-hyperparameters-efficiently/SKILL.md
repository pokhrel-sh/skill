---
name: tune-hyperparameters-efficiently
description: Plan and run a hyperparameter search with a fixed budget, sensible ranges, early pruning, noise checks and an unbiased final estimate. Use when grid search takes days, when the best trial does not reproduce, when Optuna converges on a range edge, or when the tuned model is no better on the test set. Not for proving two finished models differ; see compare-models-statistically.
license: MIT
metadata:
  subcategory: training
  technologies: optuna, scikit-learn, pytorch
  stage: optimize
  level: mid
  environment: any
  tools: python, optuna
  outputs: search space, study database, reproduced best config, unbiased score
  related: compare-models-statistically, split-data-for-honest-evaluation, track-ml-experiments, train-gradient-boosted-trees, debug-neural-network-training
  version: '1.0'
  provenance: original
---

# Tune hyperparameters efficiently

End state: a configuration that keeps its lead when retrained with new seeds, chosen within a stated budget, and scored on data the search never touched.

## Workflow

1. **Measure the noise first.** Train the default five times with different seeds. Its spread is the smallest difference the search can detect. If tuning gains are within it, spend the budget on data.
2. **Sort the parameters** into those you study, those you must re-tune for a fair comparison (nearly always the learning rate), and those you fix.
3. **Set ranges on the right scale**: log for learning rate, weight decay and regularisation; integer steps for depth. Seed the search with the known-good configuration.
4. **Choose the sampler and pruner** from the table.
5. **Fix the budget** in trials or GPU-hours in advance, and persist the study so it can resume.
6. **Read the plots.** If the best values sit within 10% of an edge, widen and continue. If a parameter shows no effect, fix it at the cheapest value.
7. **Retrain the top five with fresh seeds**, choose by mean, then evaluate once on the test set.

```python
import optuna

def objective(trial):
    lr = trial.suggest_float("lr", 1e-5, 1e-1, log=True)
    for epoch, score in enumerate(train_epochs(lr)):
        trial.report(score, epoch)
        if trial.should_prune():
            raise optuna.TrialPruned()
    return score

study = optuna.create_study(
    study_name="v3", storage="sqlite:///hpo.db", load_if_exists=True, direction="maximize",
    pruner=optuna.pruners.HyperbandPruner(min_resource=3, max_resource=60),
)
study.enqueue_trial({"lr": 3e-4})
study.optimize(objective, n_trials=60)
```

## Decisions

| Situation | Use |
|---|---|
| Up to about 20 parallel trials, one round | Random or quasi-random search |
| Sequential or lightly parallel, under 100 trials | TPE or a Gaussian process |
| Early epochs predict the final rank | Hyperband or successive halving |
| Slow starters win (large regularisation, long warm-up) | No pruning, or a longer minimum resource |
| Cross-validation folds as steps | `WilcoxonPruner`, since folds are not a learning curve |

## Pitfalls

- **Grid search wastes trials** when few parameters matter: a 5x5 grid tries only five values of each.
- **Optuna 5 changed TPE's defaults**: multivariate sampling is on for single-objective studies, and `constant_liar=True`. Crashed workers leave trials in `RUNNING`, which then repel sampling. Set `heartbeat_interval` on the storage.
- **The first 10 TPE trials are random** (`n_startup_trials`), so a 15-trial study is mostly random search.
- **`trial.report` raises for multi-objective studies**; pruning is single-objective only.
- **Learning rate and batch size interact.** Changing the batch size while the rate stays fixed is a comparison of two rates.
- **The winner's validation score is biased upwards**, and more so with more trials. Quote the test or nested score.
- **Resuming with a changed search space** mixes incompatible trials. Start a new study name.

## Verify

- A random-search run with equal budget is on the same best-so-far chart; the sampler earns its place or goes.
- Fresh-seed means of the top five overlap or separate, and the choice says which.
- The reproduced configuration comes from the stored study alone, with commit and data version attached.

## References

- [Optuna: TPESampler](https://optuna.readthedocs.io/en/stable/reference/samplers/generated/optuna.samplers.TPESampler.html)
- [Bergstra and Bengio: Random search for hyper-parameter optimization](https://www.jmlr.org/papers/v13/bergstra12a.html)
- [Google: deep learning tuning playbook](https://github.com/google-research/tuning_playbook)
