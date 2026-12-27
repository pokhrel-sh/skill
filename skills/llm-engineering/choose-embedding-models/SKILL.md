---
name: choose-embedding-models
description: Select a text embedding model by testing candidates on your own queries, then set prompts, dimensions, similarity and migration correctly. Use when picking between hosted and open embedding models, when leaderboard winners disappoint on your data, when shrinking vector storage, or when search quality dropped after swapping models. Not for index tuning; see tune-pgvector-indexes.
license: MIT
metadata:
  subcategory: retrieval
  technologies: sentence-transformers
  stage: design
  level: mid
  environment: any
  tools: python
  outputs: candidate comparison, embedding configuration, migration plan
  related: evaluate-retrieval-quality, chunk-documents-for-retrieval, implement-hybrid-search, tune-pgvector-indexes, operate-vector-databases
  version: '1.0'
  provenance: original
---

# Choose embedding models

End state: a model chosen on recall over your own queries at an acceptable latency and storage cost, with its required input format encoded in one place.

## Workflow

1. **Eliminate on hard constraints first**: licence, data residency, languages, maximum input tokens, whether you must self-host, and the re-embedding cost of the full corpus.
2. **Shortlist three to five** from a public leaderboard's *retrieval* tab in your language. The overall average mixes in classification and clustering, and some models were trained on the benchmark sets, so treat rank as a filter and not as a result.
3. **Add BM25 as a baseline.** On jargon-heavy corpora it beats many general models, and if it wins you need hybrid search rather than a bigger encoder.
4. **Apply each model's documented input format.** Many are asymmetric and expect an instruction or prefix on queries and a different one on documents. In Sentence Transformers use the pair below, which applies the stored prompts; plain `encode` may not.

   ```python
   from sentence_transformers import SentenceTransformer

   model = SentenceTransformer(MODEL_ID, truncate_dim=512)
   doc_vecs = model.encode_document(passages, normalize_embeddings=True)
   query_vecs = model.encode_query(questions, normalize_embeddings=True)
   ```

5. **Score with exact search**, not an approximate index, so index recall does not blur the comparison. A few thousand passages plus the gold ones is enough.
6. **Try smaller dimensions and quantised types** on the winner. Models trained with Matryoshka loss tolerate truncation; on others, cutting dimensions discards arbitrary information.
7. **Record the configuration** (model revision, prompts, dimension, normalisation, similarity) beside the index and refuse queries whose configuration differs.

## Decisions

| Finding | Action |
|---|---|
| Top models within noise of each other | Take the smaller or cheaper one, spend on a reranker |
| Fails on product codes and acronyms | Hybrid search; dense vectors blur rare tokens |
| Fails on domain synonyms | Fine-tune on query and passage pairs mined from clicks |
| Memory is the limit | Dimension cut, then int8 or half precision, then binary with full-precision rescoring |

Storage arithmetic: 10 million vectors of 1,536 float32 values is about 61 GB before index overhead. At 512 dimensions it is about 20 GB.

## Pitfalls

- **Forgetting to renormalise after truncation.** A shortened unit vector is no longer unit length, so inner product rankings change. Cosine distance is unaffected.
- **Missing query prefix.** Nothing errors and results stay plausible while recall falls. This is the first thing to check when a model underperforms its reputation.
- **Reusing a similarity threshold after a change.** Score ranges are model-specific; 0.8 can be a near match in one and unrelated text in another.
- **Hosted model changes.** Record the exact identifier, because vectors from two versions must never share an index.
- **Long inputs silently clipped.** Compare token counts with the model limit before blaming quality.

## Verify

- Recall@k and nDCG@10 per candidate on at least 100 real queries, with a paired bootstrap interval on the differences.
- Embedding the same string twice, once in the batch job and once in the query service, gives cosine similarity of about 1.0.
- p95 query-embedding latency is measured at production concurrency, not in a batch.

## References

- [MTEB benchmark](https://github.com/embeddings-benchmark/mteb)
- [Matryoshka representation learning](https://arxiv.org/abs/2205.13147)
- [SentenceTransformer API](https://sbert.net/docs/package_reference/sentence_transformer/model.html)
