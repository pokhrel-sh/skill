---
name: tune-pgvector-indexes
description: Choose and tune HNSW or IVFFlat indexes in pgvector for a target recall and latency, including filtered search and quantization. Use when similarity queries scan the whole table, when filtered vector search returns fewer rows than LIMIT, when recall dropped after adding an index, when index builds take hours, or when embeddings exceed 2,000 dimensions. Not for standalone vector stores; see operate-vector-databases.
license: MIT
metadata:
  subcategory: vectors
  technologies: postgresql, pgvector
  stage: optimize
  level: senior
  environment: any
  tools: psql
  outputs: index ddl, recall measurement, session settings, build plan
  related: operate-vector-databases, evaluate-retrieval-quality, choose-embedding-models, implement-hybrid-search, design-postgresql-indexes
  version: '1.0'
  provenance: original
---

# Tune pgvector indexes

End state: recall@k is a measured number at a known latency, filtered queries return full result sets, and the index fits in memory.

## Discover

- `SELECT extversion FROM pg_extension WHERE extname = 'vector'`. Behaviour differs: iterative scans arrived in 0.8.0 and are on by default for HNSW from 1.0. Before 0.8.3, vacuuming could corrupt an HNSW index, so upgrade and rebuild.
- Row count, dimensions, distance function, and the selectivity of each filter.

## Decisions

| Situation | Choice |
|---|---|
| Filter leaves a few thousand rows | No vector index: btree on the filter and an exact sort |
| General case | HNSW |
| Build time or memory is the constraint, data mostly static | IVFFlat, built **after** loading |
| 2,001-4,000 dimensions | `halfvec` expression index |
| Index larger than RAM | `halfvec`, or binary quantization with re-ranking |
| Few large tenants | Partial index per tenant, or list partitions |

## Workflow

1. **Record exact results first** as ground truth for about 100 real queries:

   ```sql
   BEGIN;
   SET LOCAL enable_indexscan = off;
   SELECT id FROM docs ORDER BY embedding <=> $1 LIMIT 10;
   ROLLBACK;
   ```

2. **Build** with enough memory for the graph:

   ```sql
   SET maintenance_work_mem = '8GB';
   SET max_parallel_maintenance_workers = 7;
   CREATE INDEX CONCURRENTLY docs_embedding_idx ON docs
     USING hnsw ((embedding::halfvec(3072)) halfvec_cosine_ops);
   ```

   The notice "hnsw graph no longer fits into maintenance_work_mem" marks the point where the build slows sharply. In containers, raise `/dev/shm` as well, because parallel builds use shared memory.
3. **Write the query so that the index applies**: `ORDER BY` the bare distance operator, ascending, with `LIMIT`, and with the same cast as the index: `ORDER BY embedding::halfvec(3072) <=> $1::halfvec(3072)`. Sorting by `1 - (a <=> b) DESC` never uses it.
4. **Raise recall with `hnsw.ef_search`** (default 40), using `SET LOCAL` per query. It must be at least the LIMIT. Rebuild with greater `m` or `ef_construction` only when a high `ef_search` stops helping.
5. **For filters**, enable `hnsw.iterative_scan = strict_order` on 0.8.x, and bound it with `hnsw.max_scan_tuples` (20,000).

## Pitfalls

- **Filters are applied after the index scan.** With 40 candidates and a filter matching 5 percent, about two rows survive. That is the cause of short result sets, and iterative scans or partial indexes are the remedy.
- **A distance threshold in WHERE regresses with iterative scans**, since the scan keeps searching for rows that cannot qualify. Put the LIMIT in a `MATERIALIZED` CTE and filter outside it.
- **Operator class must match the operator**: `vector_cosine_ops` serves `<=>` only. A mismatch simply yields a sequential scan.
- **IVFFlat built on an empty table** has meaningless centroids and poor recall for ever after. Rebuild it when the data distribution moves.
- **NULL vectors, and zero vectors under cosine distance, are not indexed**, so they vanish from results.
- **Vacuum of HNSW is slow.** After mass deletion, `REINDEX INDEX CONCURRENTLY` first, then vacuum.
- **Large vectors are stored out of line in TOAST**, so the planner underestimates the cost of an exact scan.

## Verify

- Report recall@10 as the mean overlap with ground truth, overall and **per filter value**. Averages hide failing small tenants.
- Measure p95 at production concurrency with a warm cache (`pg_prewarm`), and check `pg_relation_size` against `shared_buffers`.
- Rerun after bulk loads and on each extension upgrade.

## References

- [pgvector documentation](https://github.com/pgvector/pgvector)
- [pgvector changelog](https://github.com/pgvector/pgvector/blob/master/CHANGELOG.md)
- [HNSW paper](https://arxiv.org/abs/1603.09320)
