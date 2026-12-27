---
name: handle-missing-and-noisy-labels
description: Diagnose and repair wrong, delayed, partial or absent labels using noise audits, out-of-sample confident learning, maturity windows and positive-unlabelled methods. Use when annotators contradict each other, recent rows look falsely negative, a model keeps "failing" on examples that turn out mislabelled, or only positives were recorded. Not for setting up annotation; see build-labeling-pipelines.
license: MIT
metadata:
  subcategory: data
  technologies: cleanlab, scikit-learn
  stage: debug
  level: senior
  environment: any
  tools: python, cleanlab
  outputs: noise-rate estimate, relabel queue, maturity rule, clean test set
  related: build-labeling-pipelines, analyze-model-errors-by-slice, split-data-for-honest-evaluation, handle-class-imbalance, calibrate-predicted-probabilities
  version: '1.0'
  provenance: original
---

# Handle missing and noisy labels

End state: a measured noise rate per class, a test set verified by hand, and training data repaired by a rule that never looks at the test set.

## Workflow

1. **Classify the problem**, because the remedies differ:

   | Type | Tell-tale sign |
   |---|---|
   | Random slips | Errors spread evenly; annotators disagree at random |
   | Systematic | One annotator, source or class pair dominates |
   | Not yet known | Positive rate falls towards the present |
   | Never recorded | "Negative" really means "nobody checked" |

2. **Clean the evaluation set first**, by independent double review of *every* row, not only those the model got wrong. Correcting only its errors ratchets the score upwards.
3. **Estimate noise from a random audit.** Relabel 200-300 random rows per important class. Everything else is a guess without this number.
4. **Rank suspects with out-of-sample predictions:**

   ```python
   from cleanlab.filter import find_label_issues
   from sklearn.model_selection import cross_val_predict

   probs = cross_val_predict(model, X, y, cv=folds, method="predict_proba")
   suspects = find_label_issues(y, probs, return_indices_ranked_by="self_confidence")
   ```

   In-sample probabilities have memorised the bad labels and find almost nothing.
5. **Send suspects to people; do not auto-delete.** The list mixes real errors with hard, valuable cases. Track the precision of the top 100 to decide how far down to go.
6. **Retrain and compare** on the verified test set against both the untouched data and a control that drops the same number of random rows.

## Decisions

- **Delayed labels**: exclude rows younger than the maturity window. Choose it from the curve of label arrival by age, for example the age at which 95% have landed. For faster training, model the delay explicitly.
- **Positive-unlabelled data**: if labelled positives are a random sample of all positives, a classifier of labelled versus unlabelled ranks correctly, and dividing by its mean score on held-out labelled positives rescales it. If positives were *selected*, that assumption fails and precision cannot be measured without sampling unlabelled rows.
- **Moderate symmetric noise and plenty of data**: often leave training alone. More rows and a robust setup (label smoothing, early stopping) can beat a long cleaning project.
- **Systematic noise**: fix the source or the guideline. No loss function removes a bias shared by every label.

## Pitfalls

- Majority vote hides ambiguity. Where annotators split 60:40, train on the soft label or define an "unclear" class.
- Noise in the *test* set can reverse model rankings: the higher-capacity model that reproduces systematic errors looks better.
- Dropping suspects shifts the class mix, since rare classes are flagged more often. Compare class counts before and after.
- Filling a missing target with the feature-imputation tool manufactures labels. Rows without a target belong to semi-supervised training or nowhere.

## Verify

- Two reviewers, blind to the model, agree on the test labels at a reported kappa.
- Plot positive rate by row age: flat after the maturity cut-off.
- The cleaned-data gain exceeds that of the random-removal control across several seeds.

## References

- [Northcutt et al.: Confident Learning](https://arxiv.org/abs/1911.00068)
- [Northcutt et al.: Pervasive label errors in test sets](https://arxiv.org/abs/2103.14749)
- [Elkan and Noto: Learning classifiers from only positive and unlabeled data](https://cseweb.ucsd.edu/~elkan/posonly.pdf)
