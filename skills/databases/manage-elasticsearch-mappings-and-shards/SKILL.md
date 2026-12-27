---
name: manage-elasticsearch-mappings-and-shards
description: Control Elasticsearch mappings, size shards, and change either without downtime through aliases and reindexing. Use when "Limit of total fields [1000] has been exceeded" or mapper_parsing_exception appears, when an index turns read-only, when the cluster has thousands of tiny shards, or when a field was mapped with the wrong type. Not for ranking quality; see implement-hybrid-search.
license: MIT
metadata:
  subcategory: nosql
  technologies: elasticsearch, opensearch
  stage: operate
  level: senior
  environment: any
  tools: elasticsearch rest api
  outputs: explicit index template, shard plan, reindex runbook, ilm policy
  related: implement-hybrid-search, build-inverted-index-search-engine, design-data-retention-and-archival, design-search-and-filter-experiences
  version: '1.0'
  provenance: original
---

# Manage Elasticsearch mappings and shards

End state: mappings are explicit, shards are within a sensible size range, and applications address aliases so that any index can be rebuilt behind them.

## Workflow

1. **Inventory**: `GET _cat/shards?v&s=store:desc` and `GET _cluster/stats`. Note shard count per node, average shard size and field counts.
2. **Turn off accidental fields.** Dynamic mapping creates a field for each new JSON key, and user-supplied keys lead to the 1,000-field limit. Define a template:

   ```json
   {
     "index_patterns": ["orders-*"],
     "template": {
       "settings": { "number_of_shards": 2, "number_of_replicas": 1 },
       "mappings": {
         "dynamic": "strict",
         "properties": {
           "order_id":   { "type": "keyword" },
           "title":      { "type": "text", "fields": { "raw": { "type": "keyword", "ignore_above": 256 } } },
           "created_at": { "type": "date" },
           "attributes": { "type": "flattened" }
         }
       }
     }
   }
   ```

   `dynamic: strict` rejects the document, `false` stores but does not index the field, and `runtime` makes it searchable at query cost.
3. **Size shards**: 10-50 GB each and below 200 million documents. Primary count is fixed at creation, so calculate it from expected size. For time-based data use rollover on `max_primary_shard_size` rather than daily indices, which produce tiny shards on quiet days.
4. **Change a mapping by reindexing**, since a field's type cannot be edited:
   1. Create `orders-v2` with the right mapping, `number_of_replicas: 0` and `refresh_interval: -1`.
   2. Direct new writes to both indices, or record a timestamp for a catch-up pass.
   3. `POST _reindex?wait_for_completion=false&slices=auto`, with `"op_type": "create"` and `"conflicts": "proceed"`, so that old copies never overwrite newer documents.
   4. Restore replicas and refresh, compare counts, then swap the alias in one `_aliases` request holding both the remove and the add action.
5. **Automate age** with a lifecycle policy: rollover, force-merge once read-only, delete.

## Decisions

- **`keyword` or numeric for IDs?** Use `keyword` when you look up by exact value; numeric types are optimised for ranges.
- **`nested` or flattened objects?** Plain arrays of objects lose the link between fields of one element. `nested` retains it by storing hidden documents, which raises document count and query cost.
- **More shards or more replicas?** More replicas raise search throughput; more primaries spread indexing and shorten single large queries.

## Pitfalls

- **Raising `index.mapping.total_fields.limit`** enlarges the cluster state that every node holds. For logs, `ignore_dynamic_beyond_limit: true` keeps the document and skips the extra fields.
- **An index that became read-only** with "flood-stage watermark" sits on a node that passed 95 percent disk use (on large disks, that dropped under 100 GB free). Free space first; the block is lifted automatically once usage falls below the high watermark.
- **`ignore_above` drops long values from the index silently**, so exact searches and aggregations miss them although `_source` shows them.
- **The first document decides a dynamic type.** A price of `10` maps as `long`, and `10.5` is then indexed as 10.
- **Deep paging fails at 10,000 hits** (`max_result_window`). Use `search_after` with a point in time.
- **Reindexing needs `_source`**, and scripts or ingest pipelines run again unless you choose otherwise.
- **Force-merging an index that is still written to** creates very large segments which later merges avoid.

## Verify

- Count documents in both indices with the same query, and compare a random sample by ID.
- Replay recorded production searches against the new index, and compare latency and top results before the alias swap.
- After the swap, watch the rejected count in `GET _cat/thread_pool/write?v` and heap pressure for a peak period.

## Rollback

Swap the alias back in the same way. Keep the old index until writes accepted since the swap are either replayed or acceptable to lose.

## References

- [Size your shards](https://www.elastic.co/docs/deploy-manage/production-guidance/optimize-performance/size-shards)
- [Mapping limit settings](https://www.elastic.co/docs/reference/elasticsearch/index-settings/mapping-limit)
- [Aliases](https://www.elastic.co/docs/manage-data/data-store/aliases)
