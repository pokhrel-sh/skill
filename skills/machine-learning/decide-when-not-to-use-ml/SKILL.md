---
name: decide-when-not-to-use-ml
description: Decide between rules, optimisation, search, a manual process and a learned model, using error tolerance, label supply, decision volume and upkeep cost. Use when a team wants ML for something deterministic, when labels do not exist, when a rules engine is being replaced, or when a small model costs more to operate than it returns. Not for scoping an approved ML project; see frame-business-problem-as-ml-task.
license: MIT
metadata:
  subcategory: framing
  technologies: any
  stage: discover
  level: senior
  environment: any
  tools: none
  outputs: go or no-go memo, value ceiling estimate, rule-based alternative
  related: frame-business-problem-as-ml-task, establish-ml-baselines, compare-technical-approaches-with-decision-matrix, run-time-boxed-technical-spikes
  version: '1.0'
  provenance: original
---

# Decide when not to use ML

End state: a short memo that prices the best non-ML option, the ceiling on what a model could add, and the running cost of owning one.

## Workflow

1. **Compute the ceiling first.** Value of perfect predictions per year = decisions per year x (cost of today's errors). Assume a model captures a fraction, say 30-50%, and show the result at both ends. If that does not cover a part-time owner, stop.
2. **Try to write the rule.** Give a domain expert 50 cases and an hour. If they produce ten or fewer conditions that match the outcomes, ship those with a test per condition.
3. **Check the label supply.** Ask how many *independent positive* outcomes exist, and how many arrive each month. Below a few hundred, a learned model is hard to evaluate at all: 50 test positives give a recall estimate with roughly a plus or minus 12-point 95% interval around 75%.
4. **Ask what happens on a wrong answer**, and who notices. No detection route and high harm means a human decision, possibly with the model ranking the queue.
5. **Price upkeep**: retraining, monitoring, label collection, on-call, and explaining individual decisions. This recurs; the training notebook does not.
6. **Write the reversal condition**: the volume, error rate or rule count at which you would reopen the question.

## Decisions

| Signal | Prefer |
|---|---|
| Behaviour is fixed by policy, tax law or physics | Code or a decision table |
| Objective and constraints are known, choices are combinatorial | A solver (linear or constraint programming) |
| User is looking for a known item | Search with good filters |
| Rule list keeps growing and conditions interact | ML, using the rule outputs as features |
| Input is images, audio or free text at volume | ML; often a pretrained model without training |
| Patterns change faster than labels mature | Rules plus review; a model would always be stale |
| No labels, but text and a clear written policy | Zero-shot model behind a labelled evaluation set |

## Pitfalls

- **"We can always add ML later" needs logging today.** Record inputs as seen at decision time, the decision and the outcome. Without that, later means starting from nothing.
- **Rules create feedback too.** Cases the rule blocks never get outcomes, so a future model cannot learn from them. Let a small random share through where harm is low.
- **Averages hide the case for ML.** A rule at 90% overall may be 99% on easy traffic and 40% on the segment that costs money. Slice before rejecting.
- **A model in front of a deterministic rule** adds nondeterminism to something auditable. Keep hard constraints outside and after the model.

## Verify

- The rule was replayed on at least a month of history, with errors priced, not merely counted.
- Someone who favoured the opposite answer reviewed the assumptions and changed at least one number, or explained why none moved.
- The memo states a review date and a measurable trigger.

## References

- [Google: Rules of Machine Learning, rules 1 to 3](https://developers.google.com/machine-learning/guides/rules-of-ml)
- [Google: understand the problem before choosing ML](https://developers.google.com/machine-learning/problem-framing/problem)
- [Sculley et al.: Hidden Technical Debt in Machine Learning Systems](https://papers.nips.cc/paper_files/paper/2015/hash/86df7dcfd896fcaf2674f757a2463eba-Abstract.html)
