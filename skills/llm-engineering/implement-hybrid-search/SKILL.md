---
name: implement-hybrid-search
description: Combine keyword and vector retrieval with rank fusion so exact terms and paraphrases both surface. Use when semantic search misses part numbers, names or error codes, when keyword search misses reworded questions, when weighted score sums behave erratically, or when choosing RRF parameters in Elasticsearch, Qdrant or PostgreSQL.
license: MIT
metadata:
  subcategory: retrieval
  technologies: elasticsearch, qdrant, postgresql, pgvector
  stage: implement
  level: mid
  environment: backend service
  tools: sql client, search engine
  outputs: fused query, tuned parameters, per-arm recall report
  related: rerank-retrieved-passages, evaluate-retrieval-quality, tune-pgvector-indexes, manage-elasticsearch-mappings-and-shards, choose-embedding-models
  version: '1.0'
  provenance: original
---

# Implement hybrid search

End state: one ranked list in which either retriever can contribute a hit the other missed, with the contribution of each arm visible in logs.

## Workflow

1. **Measure each arm alone on labelled queries.** Compute the overlap of their relevant hits. If the union adds almost nothing over the better arm, fusion only adds latency.
2. **Fetch deep, fuse, then cut.** Take 50-200 from each arm even if you return 10. A document ranked 40th by both is evidence that shallow lists throw away.
3. **Fuse by rank, not by score.** BM25 is unbounded and cosine is not, so a weighted sum is dominated by whichever scale is larger for that query. Reciprocal rank fusion scores each document as the sum of `1 / (k + rank)`.
4. **Apply identical filters in both arms**: tenant, permissions, language, date.
5. **Tie-break deterministically** on document id so pagination is stable.

   In PostgreSQL with pgvector:

   ```sql
   WITH q AS (SELECT websearch_to_tsquery('english', $1) AS ts, $2::vector AS v),
   kw AS (
     SELECT d.id, row_number() OVER (ORDER BY ts_rank_cd(d.tsv, q.ts) DESC, d.id) AS r
     FROM docs d, q WHERE d.tsv @@ q.ts AND d.tenant_id = $3
     ORDER BY r LIMIT 100
   ), vec AS (
     SELECT id, row_number() OVER (ORDER BY dist, id) AS r FROM (
       SELECT d.id, d.embedding <=> (SELECT v FROM q) AS dist
       FROM docs d WHERE d.tenant_id = $3 ORDER BY dist LIMIT 100) s
   )
   SELECT id, coalesce(1.0/(60 + kw.r), 0) + coalesce(1.0/(60 + vec.r), 0) AS score
   FROM kw FULL JOIN vec USING (id) ORDER BY score DESC, id LIMIT 10;
   ```

6. **Then tune** `k` and arm weights on half the labelled queries and confirm on the other half.

## Decisions

With `k = 60` the curve is flat: a document ranked 61st in *both* lists outscores one ranked first in only one. That favours consensus. If a single exact match must win, lower `k` or put identifiers through a separate exact-match lookup ahead of fusion.

| Engine | Know this |
|---|---|
| Elasticsearch `rrf` retriever | `rank_constant` defaults to 60 and `rank_window_size` defaults to `size`, so asking for 5 results fuses only 5 per arm |
| Qdrant | `rrf` constant is configurable from 1.16 and per-prefetch weights from 1.17; `dbsf` normalises using only the returned points |
| PostgreSQL | `ts_rank_cd` has no corpus statistics, so it is not BM25: rare terms get no boost |

## Pitfalls

- **`plainto_tsquery` and `websearch_to_tsquery` AND every term.** A full natural-language question matches zero rows and the keyword arm silently disappears. OR the lexemes, or send extracted key terms.
- **Tokenisers that destroy identifiers.** `ERR-4471` may be split or stemmed. Inspect with `ts_debug` or the `_analyze` endpoint and add an untouched keyword field.
- **HNSW with a selective filter.** pgvector filters after the scan, and `hnsw.ef_search` defaults to 40, so a small tenant can get few or no rows. From 0.8.0, set `hnsw.iterative_scan`.
- **Using the fused score as a relevance threshold.** It encodes rank only. The best of a set of useless hits scores the same as the best of a good set.

## Verify

- Report recall@10 for keyword, vector and fused, split by query type (identifier, short phrase, question). Fused should not lose to the best arm on any type.
- Log the rank from each arm per returned document, and alert when one arm returns zero rows for a rising share of queries.
- Query a small tenant and confirm the full result count comes back.

## References

- [Reciprocal rank fusion paper](https://plg.uwaterloo.ca/~gvcormac/cormacksigir09-rrf.pdf)
- [Elasticsearch RRF](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/reciprocal-rank-fusion)
- [Qdrant hybrid queries](https://qdrant.tech/documentation/search/hybrid-queries/)
- [pgvector README](https://github.com/pgvector/pgvector#hybrid-search)
