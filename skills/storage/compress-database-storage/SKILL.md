---
name: compress-database-storage
description: Shrink database size with the engine's own compression, tighter types and rewrites, and measure the effect on CPU and latency. Use when a PostgreSQL or MySQL database outgrows its disk or budget, JSON or text columns dominate, SET COMPRESSION changed nothing, or someone proposes gzipping blobs in the application. Not for dead tuples left by updates; see tune-postgresql-autovacuum-and-bloat.
license: MIT
metadata:
  subcategory: retention
  technologies: postgresql, mysql, sql server
  stage: optimize
  level: senior
  environment: database server
  tools: psql, mysql, pg_repack
  outputs: size breakdown, compression test, rewrite plan with rollback, before and after metrics
  related: tune-postgresql-autovacuum-and-bloat, choose-lossless-compression, partition-large-postgresql-tables, design-clickhouse-tables-and-ingestion, tier-cold-data-to-cheap-storage
  version: '1.0'
  provenance: original
---

# Compress database storage

End state: the largest relations are smaller by a measured amount, query latency is within budget, and existing rows, not just new ones, use the new layout.

## Workflow

1. **Split the size before choosing a technique**: heap, TOAST, indexes and bloat need different remedies.

   ```sql
   SELECT c.relname,
          pg_size_pretty(pg_relation_size(c.oid)) AS heap,
          pg_size_pretty(pg_indexes_size(c.oid)) AS indexes,
          pg_size_pretty(coalesce(pg_total_relation_size(nullif(c.reltoastrelid, 0)), 0)) AS toast
   FROM pg_class c WHERE c.relkind = 'r'
   ORDER BY pg_total_relation_size(c.oid) DESC LIMIT 20;
   ```

2. **Remove before compressing.** Unused and duplicate indexes (`pg_stat_user_indexes.idx_scan = 0`, checked on replicas too) and bloat often return more than any codec, without CPU cost.
3. **PostgreSQL: use the right algorithm per column.** `ALTER TABLE t ALTER COLUMN payload SET COMPRESSION lz4;` lz4 is much faster than pglz with a similar ratio. It became the default in PostgreSQL 19 when compiled in; 18 and earlier default to pglz. See what is stored with `SELECT pg_column_compression(payload), count(*) FROM t TABLESAMPLE SYSTEM (1) GROUP BY 1;`.
4. **Check the threshold.** Compression starts only when a *row* exceeds about 2 KB. A table of 1.5 KB JSON documents is stored raw whatever the setting. Lower the table's `toast_tuple_target`, or batch small records.
5. **MySQL InnoDB**: `ROW_FORMAT=COMPRESSED` keeps compressed and uncompressed copies in the buffer pool, so test under real memory pressure. Transparent page compression (`COMPRESSION='zstd'`) punches holes in the file and needs file system support.
6. **Rewrite existing data in batches**, or let new partitions adopt the setting and leave old ones until they expire.
7. **Measure on a restored copy** with production queries before touching the primary.

## Pitfalls

- **`SET COMPRESSION` affects future values only.** An `UPDATE t SET payload = payload`, `VACUUM FULL` or `INSERT ... SELECT` can carry the already compressed datum over untouched. Force recompression by making a new value, for example `payload = (payload::text)::jsonb`, or by dump and restore.
- **`VACUUM FULL` takes an exclusive lock** and needs room for a complete second copy. Prefer `pg_repack`, or partition swaps.
- **Rewriting a whole table** generates WAL equal to its size, delays replicas and creates bloat. Work in batches with pauses that follow replica lag.
- **Application-side gzip** hides fields from SQL and indexes, stops TOAST from helping and spreads codec knowledge over every client. Reserve it for blobs the database never inspects.
- **Column padding.** In PostgreSQL a `bigint` following a `boolean` wastes seven bytes per row. Order fixed-width columns from widest to narrowest when creating large tables.
- **Partial reads get slower.** Fetching one key from a 200 KB compressed document decompresses all of it. Extract hot fields into real columns.
- **Storage bills that do not fall**: many managed services cannot shrink an allocated volume.

## Rollback

Settings revert with another `ALTER TABLE`; rewritten rows do not need to change back, since each value records its own algorithm. Keep a verified backup from before the rewrite, and check that every replica's build supports lz4 before the first lz4 value is written.

## Verify

- `pg_column_compression` on a sample shows the target method for old and new rows.
- The size query, run again after vacuum, shows the predicted reduction in the predicted relation.
- 95th percentile latency and CPU for the ten most expensive statements stay within the agreed limits during a peak.
- Row count and an aggregate checksum of the converted column match the pre-change copy.

## References

- [PostgreSQL TOAST](https://www.postgresql.org/docs/current/storage-toast.html)
- [ALTER TABLE: SET COMPRESSION](https://www.postgresql.org/docs/current/sql-altertable.html)
- [InnoDB page compression](https://dev.mysql.com/doc/refman/8.4/en/innodb-page-compression.html)
