---
name: frame-business-problem-as-ml-task
description: Turn a business request into a prediction contract covering unit, prediction time, label, horizon, action, costs and offline metric before any modelling. Use when someone asks to "predict churn" or "use AI for X", when a model scored well offline but nobody acts on it, or when stakeholders disagree about what the target means. Not for deciding whether ML is warranted at all; see decide-when-not-to-use-ml.
license: MIT
metadata:
  subcategory: framing
  technologies: any
  stage: discover
  level: senior
  environment: any
  tools: sql client, notebook
  outputs: prediction contract, label query, cost matrix, offline-to-online metric map
  related: decide-when-not-to-use-ml, establish-ml-baselines, choose-ml-evaluation-metrics, prevent-data-leakage, turn-vague-requests-into-testable-requirements
  version: '1.0'
  provenance: original
---

# Frame a business problem as an ML task

End state: a one-page contract that a second engineer could turn into the same training table, row for row, without asking you anything.

## Workflow

1. **Start from the action, not the prediction.** Write "When the score is X, PERSON or SYSTEM does Y, within Z hours, and can do it N times a day." If nobody can finish that sentence, stop. N sets the metric: a retention team that makes 200 calls a day needs precision in the top 200, not AUC.
2. **Fix four timestamps** for every example:
   - *prediction time*: when the score is needed;
   - *feature cutoff*: the latest data actually landed by then, usually earlier because of pipeline lag;
   - *label window*: start and end of the outcome period;
   - *label maturity*: when the outcome is finally known (chargebacks can take months).
3. **Leave a gap** between prediction time and the label window at least as long as the action takes. A churn model that fires the day before cancellation is accurate and useless.
4. **Write the label as a query** and run it on history. Hand-check 30 positives and 30 negatives with a domain owner. Disagreement here is the ceiling on model quality.
5. **Price the four outcomes** in money or minutes. For a calibrated probability, act when `p > cost_fp / (cost_fp + cost_fn)`, with costs measured relative to the correct decision. A 1:20 ratio puts the threshold near 0.05, not 0.5.
6. **Name the metric chain**: training loss, offline metric, online metric, business metric. State which link is assumed rather than measured.

## Decisions

| Situation | Frame as |
|---|---|
| Fixed capacity, act on the best few | Ranking; evaluate at that capacity |
| Different cost per case | Probability plus an expected-value rule |
| "Will it happen, and when", many cases unfinished | Time-to-event, not a classifier that drops censored rows |
| The action changes the outcome | Uplift or an experiment. A risk score finds who will leave, not who can be persuaded |
| Numeric target only ever compared with a cut-off | Classification at that cut-off, if the cut-off is stable |

## Pitfalls

- **The label is a past decision.** "Was flagged as fraud" teaches the model to imitate the old reviewers, including what they never looked at.
- **Selective labels.** Repayment is known only for approved loans, so offline scores say nothing about rejected applicants. Reserve a small randomised slice, or state the limit.
- **Proxy drift.** Clicks stand in for satisfaction until the system optimises for clicks. Pair every proxy with a guardrail metric.
- **Unit mismatch.** Training per transaction while acting per customer lets heavy users dominate the loss and the evaluation.

## Verify

- Two people run the label query independently and get identical row counts and positive rate.
- Replay last quarter with a perfect oracle: if even that would not repay the project, the framing is wrong.
- Every contract field has an owner's sign-off, including who acts on the score.

## References

- [Google: Introduction to ML problem framing](https://developers.google.com/machine-learning/problem-framing)
- [Google: Rules of Machine Learning](https://developers.google.com/machine-learning/guides/rules-of-ml)
- [Elkan: The Foundations of Cost-Sensitive Learning](https://cseweb.ucsd.edu/~elkan/rescale.pdf)
