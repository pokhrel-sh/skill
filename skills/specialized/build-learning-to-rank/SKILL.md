---
name: build-learning-to-rank
description: Train and deploy a ranking model over search candidates using judged or click data, with position-bias correction and interleaved evaluation. Use when hand-tuned boosts conflict, offline NDCG improves but users do not click more, or a ranker trained on clicks keeps repeating the old order. Not for recommending without a query; see build-recommendation-models.
license: MIT
metadata:
  subcategory: search-and-ads
  technologies: xgboost, lightgbm, python, search
  stage: implement
  level: senior
  environment: ml training and search service
  tools: xgboost or lightgbm
  outputs: training set, ranking model, feature logging, online experiment
  related: build-inverted-index-search-engine, build-recommendation-models, evaluate-retrieval-quality, rerank-retrieved-passages, calibrate-predicted-probabilities
  version: '1.0'
  provenance: original
---

# Build learning to rank

End state: a model reranks the top few hundred candidates, beats the tuned baseline in an online test, and can be traced to logged features that match those used in training.

## Workflow

1. **Check recall first.** If the right document is absent from the candidates, no ranker can help. Measure recall at the reranking depth and repair retrieval before continuing.
2. **Log features at serving time**, along with query, candidates, positions and impressions. Recomputing features later uses future popularity and prices, and the leak looks like an excellent model.
3. **Build labels.**

   | Source | Strength | Weakness |
   |---|---|---|
   | Human grades 0 to 4 | Unbiased by position | Costly; a few thousand queries |
   | Clicks | Plentiful | Biased by position and presentation |
   | Purchases, long dwell | Close to the goal | Sparse |

4. **Correct position bias.** Estimate examination probability by swapping adjacent results for a small slice of traffic, then weight each click by its inverse, with a cap near 10 to 20 to limit variance. XGBoost offers `lambdarank_unbiased=true` as an alternative that estimates it jointly.
5. **Split by query, and by time.** Splitting by row puts the same query in both sets.
6. **Train gradient-boosted trees with LambdaMART** before any neural model.

   ```python
   import xgboost as xgb

   def fit(x, y, qid, x_val, y_val, qid_val):
       ranker = xgb.XGBRanker(
           objective="rank:ndcg",
           eval_metric="ndcg@10",
           lambdarank_pair_method="topk",
           lambdarank_num_pair_per_sample=13,
           early_stopping_rounds=50,
           n_estimators=2000,
           learning_rate=0.05,
       )
       return ranker.fit(x, y, qid=qid, eval_set=[(x_val, y_val)], eval_qid=[qid_val])
   ```

   Rows must be grouped so that equal `qid` values are contiguous.
7. **Evaluate online with interleaving** first. It detects preference with far less traffic than a split test. Confirm the business metric with an A/B test afterwards.

## Pitfalls

- NDCG uses exponential gain by default (`2^label - 1`), so raw click counts as labels overflow or dominate. Map them to small grades, or set `ndcg_exp_gain=false`.
- Queries whose documents all have the same label contribute no gradient, yet many toolkits score them as a perfect 1.0 and inflate the average. Drop them from evaluation.
- Scores are comparable within one query only. Do not use a fixed cut-off or blend them across queries without calibration.
- Unclicked does not mean irrelevant if the user never scrolled that far. Keep only documents above, or just below, the lowest click.
- Including the old ranker's score as a feature lets the model copy it. Inspect feature gain, and train once without it.
- A better model on yesterday's candidates may be worse on its own, since it surfaces unlabelled items. Offline figures count these as irrelevant.

## Verify

- A pure position baseline and the current production order are both reported beside the model on the same queries.
- Recompute features for 1,000 served results; they equal the logged values.
- Break results down by head, middle and tail queries, and by empty-history items.
- Latency for the full candidate set fits the budget at the 99th percentile, with a fallback to the base order on timeout.

## References

- [XGBoost learning to rank tutorial](https://xgboost.readthedocs.io/en/stable/tutorials/learning_to_rank.html)
- [Joachims et al., unbiased learning to rank with biased feedback](https://arxiv.org/abs/1608.04468)
- [LightGBM parameters, lambdarank](https://lightgbm.readthedocs.io/en/latest/Parameters.html)
