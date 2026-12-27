---
name: evaluate-retrieval-quality
description: Measure search or RAG retrieval with labelled queries, the right metric per use, pooled judgements and confidence intervals. Use when comparing chunking, embeddings or rerankers, when "it feels better" is the only evidence, when recall looks low because relevant results were never labelled, or when building a retrieval regression gate. Not for grading final answers; see build-llm-evaluation-suites.
license: MIT
metadata:
  subcategory: retrieval
  technologies: any
  stage: test
  level: mid
  environment: any
  tools: python
  outputs: labelled query set, metric report, regression gate
  related: implement-hybrid-search, rerank-retrieved-passages, choose-embedding-models, compare-models-statistically, diagnose-poor-rag-answers
  version: '1.0'
  provenance: original
---

# Evaluate retrieval quality

End state: a labelled query set that outlives re-chunking, a metric tied to how results are used, and a comparison that states its uncertainty.

## Workflow

1. **Sample queries from real logs**, stratified by type and frequency. Keep misspellings and fragments. If you must synthesise from documents, generated questions reuse the passage's vocabulary and flatter keyword search, so paraphrase them and label them as synthetic.
2. **Label by document id and character span**, not chunk id. A retrieved chunk is a hit if it overlaps the span enough to answer.
3. **Pool before judging.** Run every candidate system, take the union of their top 20, shuffle, hide the source and judge that. Labels gathered from one system's results make every other system look worse.
4. **Use graded labels** where partial answers exist: 0 irrelevant, 1 related, 2 sufficient. Have two people judge 50 pairs and settle disagreements in a written guideline.
5. **Compute the metrics** and keep per-query values.
6. **Compare systems pairwise per query** with a bootstrap over queries. Report the interval on the difference.
7. **Read the ten worst regressions.** They usually share one cause.

## Decisions

| Use of results | Primary metric |
|---|---|
| Passages fed to a model | Recall at the token budget you send; order matters less |
| First-stage candidates for a reranker | Recall@100 |
| Results list read by people | nDCG@10 |
| One right answer | MRR, or success@1 |
| Questions needing several facts | Share of queries with *all* required spans retrieved |

The last row matters more than it seems: mean recall of 0.75 on four-fact questions can mean that almost none are answerable.

## Pitfalls

- **Unjudged treated as irrelevant.** After adding a new retriever, check the unjudged rate in its top 10. If it is above a few percent, judge those results before reading any metric.
- **Evaluating through the approximate index.** You measure model and index recall together. Run exact search once to separate them, then track the index's own recall against it.
- **Averages across query types.** A gain on long questions can hide a collapse on identifiers, which users notice first.
- **Precision@10 where only one relevant document exists.** Its ceiling is 0.1, so it looks terrible forever. nDCG normalises for this.
- **Model-made relevance labels taken on trust.** Measure agreement with people on a sample per query type, and never let the same model family produce the queries, the labels and the reranking.
- **Queries with no relevant document.** They have undefined recall and are often dropped. Count them separately; the wanted result there is nothing above the cut-off.

## Verify

- Shuffle a system's results at random. The metric must collapse; if it does not, the labels or code are wrong.
- Cross-check one metric with an established implementation such as `ranx` or `trec_eval`. Tie handling and nDCG gain formulas differ between libraries.
- The gate in CI pins corpus snapshot, labels and index settings, and fails on the lower bound of the difference, not on the point estimate.

## References

- [trec_eval](https://github.com/usnistgov/trec_eval)
- [ranx metrics library](https://github.com/AmenRa/ranx)
- [Sentence Transformers evaluators](https://sbert.net/docs/package_reference/sentence_transformer/evaluation.html)
