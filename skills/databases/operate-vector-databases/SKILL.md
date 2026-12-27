---
name: operate-vector-databases
description: Size, monitor, re-embed and back up a dedicated vector store such as Qdrant, Milvus or Weaviate in production. Use when search quality drops with no code change, when switching embedding models, when memory usage outgrows nodes, when deleted documents still surface, or when tenants must be isolated in one collection. Not for vectors inside PostgreSQL; see tune-pgvector-indexes.
license: MIT
metadata:
  subcategory: vectors
  technologies: qdrant, milvus, weaviate
  stage: operate
  level: senior
  environment: any
  tools: vector database api
  outputs: capacity plan, recall monitor, re-embedding runbook, restore test
  related: tune-pgvector-indexes, evaluate-retrieval-quality, choose-embedding-models, build-retrieval-augmented-generation, verify-backups-by-restoring
  version: '1.0'
  provenance: original
---

# Operate vector databases

End state: the store can be rebuilt from a source of truth, recall is monitored like latency, and an embedding model change is a routine alias switch.

## Workflow

1. **Keep the source of truth elsewhere.** Store text, metadata, content hash, chunker version and embedding model version in a primary database or object storage. The vector store is a derived index.
2. **Estimate memory**: for float32 vectors held in RAM, start with `vectors x dimensions x 4 bytes x 1.5`, then add payload indexes. Ten million 1,024-dimension vectors come to about 61 GB. Compare scalar quantization (a quarter of the vector size) with original vectors on disk for rescoring before adding nodes.
3. **Create payload indexes before loading.** In Qdrant, the filter-aware links in the HNSW graph are created only for fields already indexed at graph build time. An index added later needs an HNSW rebuild to have the full effect.
4. **Make writes idempotent**: derive the point ID deterministically from document and chunk IDs, and upsert. When a document shrinks from ten chunks to six, delete by document ID first, or four stale chunks remain searchable.
5. **Monitor recall continuously.** Each hour, send about 50 sampled production queries twice, once as normal and once with exact search (Qdrant: `"params": {"exact": true}`), and chart the overlap. This separates index degradation from a change in the embeddings.
6. **Reconcile** counts and IDs per source with the primary store daily, and repair both missing and orphaned points.

## Change the embedding model

Vectors from different models are not comparable, even at equal dimensions. Mixing them does not fail; it returns plausible nonsense.

1. Create a new collection and record the model version in its name.
2. Dual-write new and changed documents to both.
3. Backfill from stored text, rate-limited, with progress tracked by document ID.
4. Evaluate on a labelled query set, and re-tune score thresholds, since score distributions differ by model.
5. Switch the collection alias **and** the query-side embedding model together. A query from the old model against the new collection is the typical failure at this point, so resolve both from a single configuration value.
6. Keep the old collection for a week as the rollback.

## Decisions

| Tenancy | When |
|---|---|
| One collection, indexed tenant field, mandatory filter | Many small tenants |
| Dedicated shard or partition | A few large tenants |
| Collection per tenant | Fewer than some dozens, or contractual separation; overhead grows per collection |

Apply the tenant filter in one server-side function, never from client input.

## Pitfalls

- **Bulk loading while indexing** builds the graph repeatedly. Defer indexing during the load, then wait for the collection to report itself optimised before taking traffic.
- **Unindexed fresh segments are searched exhaustively**, so latency rises after large writes and recovers on its own.
- **Acknowledged is not always searchable.** Write calls may return before application; use the wait or consistency option in read-after-write tests.
- **Deleted points occupy the graph** until segments are rewritten, and heavy churn lowers recall.
- **Replication is not a backup.** A bad re-embedding job is replicated immediately.

## Verify

- Restore a snapshot to an empty cluster, run the labelled queries, and record time to serving.
- Search as tenant A for text that exists only in tenant B, and expect nothing.
- Lose one node under load and compare recall and error rate during recovery.
- Delete a document and confirm that it is gone within the promised time.

## References

- [Qdrant capacity planning](https://qdrant.tech/documentation/capacity-planning/)
- [Qdrant indexing](https://qdrant.tech/documentation/manage-data/indexing/)
- [Milvus in-memory and on-disk indexes](https://milvus.io/docs/index.md)
