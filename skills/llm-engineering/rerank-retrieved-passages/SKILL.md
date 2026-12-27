---
name: rerank-retrieved-passages
description: Add a second-stage reranker that reorders first-stage candidates with a cross-encoder or model, sized to a latency budget. Use when the right passage is retrieved but sits at position 20, when too many irrelevant passages reach the prompt, or when deciding candidate depth, truncation and score cut-offs. Not for passages that were never retrieved; see implement-hybrid-search.
license: MIT
metadata:
  subcategory: retrieval
  technologies: sentence-transformers
  stage: optimize
  level: mid
  environment: backend service
  tools: python
  outputs: reranking stage, depth and latency curve, cut-off rule
  related: implement-hybrid-search, evaluate-retrieval-quality, build-retrieval-augmented-generation, reduce-llm-latency
  version: '1.0'
  provenance: original
---

# Rerank retrieved passages

End state: the few passages sent to the generator contain the gold evidence nearly as often as the full candidate list does, inside a fixed latency budget.

## Workflow

1. **Confirm there is headroom.** Compare recall@50 with recall@5 from the first stage. Reranking can only recover that gap. If recall@50 is itself poor, fix retrieval.
2. **Set the budget**, then derive depth. A cross-encoder runs one forward pass per query-passage pair, so cost is linear in candidates and grows with passage length.
3. **Score pairs in one batch** on a warm model:

   ```python
   from sentence_transformers import CrossEncoder

   reranker = CrossEncoder(MODEL_ID)
   scores = reranker.predict([(query, p.text) for p in candidates], batch_size=32)
   ranked = sorted(zip(candidates, scores), key=lambda x: -x[1])[:8]
   ```

4. **Include the title and section path in the passage text.** The reranker sees nothing else, and a bare paragraph is as ambiguous to it as to a person.
5. **Sweep depth** at 20, 50, 100 and 200 and plot recall@final against p95 latency. Stop where the curve flattens.
6. **Deduplicate after scoring**, before the cut. Reranking pulls near-copies together at the top, where they consume every slot.
7. **Fail open.** On timeout, return the first-stage order and count the event.

## Decisions

| Option | Fits when |
|---|---|
| Small open cross-encoder | Self-hosted, tight latency, general language |
| Hosted rerank endpoint | No GPU, multilingual, data may leave your network |
| Language model scoring a list | Relevance needs instructions ("prefer the policy in force on that date"); tolerates seconds, low volume |
| Late interaction (multi-vector) | Large candidate sets, storage is affordable |
| None | The generator already handles 20 passages well and cost is acceptable |

How many to keep: test 5, 10 and 20 on answer correctness, not on ranking metrics. One published study found 20 passages better than 5 or 10; your documents and model may disagree.

## Pitfalls

- **Silent truncation.** Query and passage share the model's maximum length, often 512 tokens. The end of a long passage is never read, so evidence in the last paragraph scores as irrelevant. Score windows and take the maximum.
- **A fixed score threshold copied from a blog.** Some models output raw logits, others a sigmoid value between 0 and 1. Calibrate the cut-off on your own labelled pairs, and recheck when the model changes.
- **Benchmark-trained models on unusual text.** Reranking can lower quality on code, tables or a language missing from training. Keep the "no reranker" row in every comparison.
- **Listwise prompts with position bias.** Language models favour items shown early. Shuffle the input order or use overlapping windows, and validate that every returned id was in the input.
- **Reranking before permission filters.** It wastes the budget on passages the user cannot see and leaves too few afterwards.

## Verify

- nDCG@10 and recall@final improve over the first-stage order with a paired interval that excludes zero.
- p95 latency at production concurrency includes queueing on the reranker, not just model time.
- Inject a passage that answers the question only in its final sentence and check that it still ranks.
- Kill the reranker in staging. Search keeps answering, and the fallback counter rises.

## References

- [Sentence Transformers cross-encoder usage](https://sbert.net/docs/cross_encoder/usage/usage.html)
- [Retrieve and re-rank](https://sbert.net/examples/sentence_transformer/applications/retrieve_rerank/README.html)
- [Contextual retrieval, with reranking depth](https://www.anthropic.com/engineering/contextual-retrieval)
