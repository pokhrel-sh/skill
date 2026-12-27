---
name: build-recommendation-models
description: Build a retrieval plus ranking recommender from implicit feedback, with popularity baselines, temporal evaluation, exposure correction and guardrails. Use when recommending products, media or content from clicks, when recall@k looks good but users see the same popular items, when new items never surface, or when offline gains vanish online. Not for text search relevance; see implement-hybrid-search.
license: MIT
metadata:
  subcategory: modeling
  technologies: pytorch, implicit
  stage: implement
  level: senior
  environment: any
  tools: python, vector index
  outputs: candidate generator, ranker, offline report, exposure log schema
  related: analyze-ab-tests, choose-embedding-models, operate-vector-databases, implement-hybrid-search, serve-models-at-low-latency
  version: '1.0'
  provenance: original
---

# Build recommendation models

End state: a two-stage system that beats popularity on a time-based split, logs what it showed and why, and has an experiment plan for the claim that matters.

## Workflow

1. **Log exposures before modelling**: request ID, user, item, position, the policy that chose it, its score and the outcome. Without impressions, "not clicked" and "never seen" are the same row.
2. **Set two baselines**: popularity over a recent window (tune the window; seven days often beats all time), and item-to-item co-occurrence normalised by popularity.
3. **Split by time.** Train before T, test on interactions after T, across all users. Leave-last-out per user lets the model see the future through other users.
4. **Retrieve hundreds** by matrix factorisation or a two-tower model with nearest-neighbour lookup. Judge this stage by recall at the number of candidates handed on.
5. **Rank those hundreds** with a booster or network using context and cross features. Judge by NDCG at the visible slots.
6. **Apply rules last**: availability, already purchased, diversity, minimum exposure for new items. Then measure again, because filters can empty a slate.
7. **Reserve a small exploration share** with known probabilities. It feeds new items and makes off-policy evaluation possible.

## Decisions

| Situation | Choose |
|---|---|
| Under roughly 100,000 interactions | Co-occurrence or implicit ALS |
| Catalogue turns over weekly | Content features in the item tower, not ID embeddings alone |
| Session intent dominates (anonymous traffic) | Sequence or next-item model |
| Repeat purchase domain | "Buy again" as a separate row |
| Optimising a business value | Rank by p(event) x value, which needs calibrated outputs |

## Pitfalls

- **Metrics on 100 sampled negatives can reverse the order of two models** relative to full ranking. Score the whole catalogue, or at least the full candidate set.
- **In-batch negatives penalise popular items**, because they appear as negatives in proportion to popularity. Subtract the log of the sampling probability from the logit (logQ correction).
- **Position bias.** The top slot is clicked because it is on top. Feed position as a training feature and fix it to a constant at serving, or weight by inverse propensity.
- **Feedback loop.** Training on what the last model showed narrows the catalogue. Track catalogue coverage and the share of impressions held by the top 1% of items.
- **Offline replay favours the logging policy**: a new model gets no credit for good items nobody was shown. Treat offline gains as permission to run a test.
- **Tower version skew.** User vectors from today's model against last week's item index produce plausible nonsense. Version and swap both together.

## Verify

- Recall and NDCG by user activity band and by item age, not only overall; new items have a non-zero recall.
- For 20 familiar accounts, read the slates and explain the worst item.
- Approximate search recall against exact search is at least the level you budgeted, measured on live queries.
- The online test's primary metric is a user outcome with a retention or returns guardrail, not click-through alone.

## References

- [Krichene and Rendle: On sampled metrics for item recommendation](https://dl.acm.org/doi/10.1145/3394486.3403226)
- [Yi et al.: Sampling-bias-corrected neural modeling](https://research.google/pubs/sampling-bias-corrected-neural-modeling-for-large-corpus-item-recommendations/)
- [Google: recommendation systems course](https://developers.google.com/machine-learning/recommendation)
