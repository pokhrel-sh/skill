---
name: design-clickhouse-tables-and-ingestion
description: Choose ClickHouse sorting keys, partitions, engines and insert patterns so that queries skip data and merges keep up. Use when "Too many parts" (TOO_MANY_PARTS) appears, when a filtered query still reads most of the table, when ReplacingMergeTree shows duplicates, when a materialized view misses rows, or when planning an events or logs table.
license: MIT
metadata:
  subcategory: nosql
  technologies: clickhouse
  stage: design
  level: senior
  environment: any
  tools: clickhouse-client
  outputs: table ddl, ingestion settings, rollup views, skipping evidence
  related: choose-database-engine, partition-and-cluster-datasets, store-time-series-with-timescaledb, compress-database-storage
  version: '1.0'
  provenance: original
---

# Design ClickHouse tables and ingestion

End state: the main queries read a small share of granules, active parts per partition stay flat under peak ingest, and rollups agree with the raw data.

## Workflow

1. **Derive `ORDER BY` from the filters.** The primary index is sparse, with one mark per 8,192 rows, and it only skips data along the sorting prefix. Put columns filtered by equality first, **lowest cardinality first**, and time later:

   ```sql
   CREATE TABLE events (
     tenant_id  UInt32,
     event_type LowCardinality(String),
     ts         DateTime64(3) CODEC(Delta, ZSTD),
     user_id    UInt64,
     amount     Decimal(18, 4),
     props      String CODEC(ZSTD(3))
   ) ENGINE = MergeTree
   PARTITION BY toYYYYMM(ts)
   ORDER BY (tenant_id, event_type, ts)
   TTL toDateTime(ts) + INTERVAL 13 MONTH
   SETTINGS ttl_only_drop_parts = 1;
   ```

   The sorting key cannot be altered later except by appending newly added columns, so test it on a sample first.
2. **Partition for deletion, not for speed.** Monthly is a sound default. Partitioning by tenant or by hour multiplies parts, and parts never merge across partitions.
3. **Batch the inserts.** Each synchronous insert creates at least one part per partition touched. Aim for 10,000-100,000 rows per insert, about one insert per second per table.
4. **If clients cannot batch, let the server do it** with `async_insert = 1` and `wait_for_async_insert = 1`. It became the default in 26.3, so check `system.settings` rather than assuming either way. Setting the wait to 0 acknowledges data that can still be lost, with the error never reaching the client.
5. **Choose the engine** from the table below.
6. **Prove skipping** with `EXPLAIN indexes = 1 SELECT ...`, which prints selected and total granules per index.

## Decisions

| Need | Engine or feature |
|---|---|
| Append-only facts | `MergeTree` |
| Latest version per key | `ReplacingMergeTree(version)`, reading with `FINAL` or `argMax` |
| Pre-aggregated rollup | Materialized view into `AggregatingMergeTree` with `-State` and `-Merge` functions |
| Second access path on the same rows | Projection, or a second table fed by a view |
| Filter on a column outside the key | Skipping index, useful only if values cluster with the sort order |

## Pitfalls

- **ReplacingMergeTree deduplicates at merge time**, at an unspecified moment, and only within a partition. If the version of a row can change its month, both copies remain forever.
- **A materialized view is an insert trigger on its leftmost source table.** It sees only the inserted block, so aggregates over the block are partial, changes to joined tables are not seen, and existing rows are not processed. Backfill separately, up to a cut-off timestamp.
- **Raising `parts_to_throw_insert`** (3,000 per partition by default) hides the problem until merges are hopeless. Reduce the insert count instead.
- **`Nullable` stores an additional file** and blocks some optimisations. Use a default value unless null has its own meaning.
- **`ALTER TABLE ... UPDATE` rewrites whole parts** in the background. It is an operation for corrections and not for OLTP.
- **A wide `SELECT *` reads every column file.** Name columns explicitly.
- **Retried inserts are deduplicated only within a window**, and only if the block is identical. Plain `MergeTree` has that window set to 0.

## Verify

- `system.query_log`: `read_rows` divided by `result_rows` for the ten main queries, before and after a key change.
- `SELECT partition, count() FROM system.parts WHERE active AND table = 'events' GROUP BY partition` stays stable over an hour at peak.
- Compare rollup totals with the raw table per day; include days with late data.
- Send the same batch twice, and two versions of one key, and check what the user-facing query returns.

## References

- [Choosing a primary key](https://clickhouse.com/docs/best-practices/choosing-a-primary-key)
- [Asynchronous inserts](https://clickhouse.com/docs/optimize/asynchronous-inserts)
- [ReplacingMergeTree](https://clickhouse.com/docs/engines/table-engines/mergetree-family/replacingmergetree)
