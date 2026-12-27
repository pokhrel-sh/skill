---
name: build-labeling-pipelines
description: Run annotation as a measured production process with a tested guideline, gold items, agreement statistics, adjudication and sampling that keeps the evaluation set unbiased. Use when starting human or model-assisted labelling, when annotators disagree, when vendor quality is unknown, or when active learning is proposed. Not for repairing labels you already have; see handle-missing-and-noisy-labels.
license: MIT
metadata:
  subcategory: data
  technologies: any
  stage: implement
  level: mid
  environment: any
  tools: python, annotation tool
  outputs: labelling guideline, gold set, agreement report, label table with provenance
  related: handle-missing-and-noisy-labels, split-data-for-honest-evaluation, build-llm-judges, train-image-classifiers, build-content-moderation-pipeline
  version: '1.0'
  provenance: original
---

# Build labelling pipelines

End state: each label records who, when, under which guideline version and with what confidence, and agreement is known before the bulk spend.

## Workflow

1. **Draft the guideline from real cases.** Label 100 items yourself with a colleague, separately. Each disagreement becomes a rule with an example and a counter-example. Include "cannot tell" as an explicit answer.
2. **Pilot before paying.** Three people label the same 100-200 items. Compute Krippendorff's alpha or kappa *per class*. Low agreement on one class is a definition problem; low agreement for one person is a training problem.
3. **Revise and repeat with fresh items.** Reusing the pilot items measures memory. Around 0.8 is a common target; between 0.67 and 0.8, treat conclusions as tentative; below that, change the task.
4. **Build a gold set** of adjudicated items and mix about 5% of them, unmarked, into each batch. Rotate them, because annotators learn to recognise repeats.
5. **Sample in two separate streams**: a uniform random stream for evaluation, and any stream you like for training (uncertainty, rare-class search, heavy slices). Tag every row with its stream and inclusion probability.
6. **Overlap 10% continuously** and route disagreements to an adjudicator whose decision also updates the guideline.
7. **Store labels append-only**: `item_id, label, annotator, guideline_version, started_at, submitted_at, stream`. Derive the consensus as a view.

## Decisions

| Choice | Prefer when |
|---|---|
| One label per item plus overlap sample | Clear task, large volume |
| Three labels per item | Subjective task, or any evaluation data |
| Model pre-labels, human corrects | Model is already strong and items are slow to label |
| Pairwise "which is better" | Absolute scores drift between people |
| Weighted consensus (Dawid-Skene, CROWDLAB) | Annotators differ clearly in skill |

## Pitfalls

- **Raw percent agreement misleads.** With 95% negatives, two people clicking at random in that proportion agree about 90% of the time. Conversely, kappa can look poor at extreme prevalence despite good work, so report both with the class counts.
- **Pre-labels anchor people.** Agreement climbs because everyone accepts the suggestion. Keep a blind slice without suggestions and compare the error rates.
- **Active learning poisons evaluation.** Uncertainty-sampled items are the hard ones, so a test set drawn from them understates accuracy and distorts prevalence.
- **Guideline changes split the dataset.** Labels from v1 and v3 may not mean the same. Relabel a bridge sample of 200 old items and quantify the shift before merging.
- **Speed bonuses** produce default answers. Watch median time per item and each person's label distribution against the pool.
- **Personal data in the queue.** Redact before export to a vendor; removing it from their tool later is hard to confirm.

## Verify

- Accuracy on hidden gold items, per annotator and per class, with a stop rule (for example pause below 90%).
- Learning curve: train on 25, 50, 75 and 100% of labels. If the curve is flat, stop buying labels and improve something else.
- Rebuild the consensus table from raw records and get identical counts.

## References

- [Krippendorff: Computing Krippendorff's alpha-reliability](https://repository.upenn.edu/handle/20.500.14332/2089)
- [Goh et al.: CROWDLAB, supervised learning to infer consensus labels](https://arxiv.org/abs/2210.06812)
- [Google PAIR: data collection and evaluation](https://pair.withgoogle.com/chapter/data-collection/)
