---
name: store-time-series-with-timescaledb
description: Set up TimescaleDB hypertables with sensible chunk sizes, columnstore settings, continuous aggregates and retention that do not destroy each other. Use when metrics or sensor tables in PostgreSQL outgrow memory, when dashboards aggregate raw rows, when "cannot create a unique index without the column" appears, or when a continuous aggregate lost history after retention ran.
license: MIT
metadata:
  subcategory: nosql
  technologies: timescaledb, postgresql
  stage: implement
  level: mid
  environment: any
  tools: psql
  outputs: hypertable ddl, compression and retention policies, continuous aggregates
  related: partition-large-postgresql-tables, design-clickhouse-tables-and-ingestion, design-data-retention-and-archival, model-cassandra-partitions
  version: '1.0'
  provenance: original
---

# Store time series with TimescaleDB

End state: recent chunks fit in memory, older ones are columnar, dashboards read pre-aggregated data, and deleting raw rows leaves the aggregates intact.

## Discover

- Check `SELECT extversion FROM pg_extension WHERE extname = 'timescaledb'`; the API changed considerably around 2.18-2.23.
- Check the edition. Columnstore, continuous aggregates and policies are under the Timescale License, and several managed PostgreSQL services ship only the Apache edition or no extension at all.

## Workflow

1. **Create the hypertable** (2.20+ syntax; before that, use `create_hypertable` on an ordinary table):

   ```sql
   CREATE TABLE readings (
     ts        timestamptz NOT NULL,
     sensor_id bigint      NOT NULL,
     value     double precision
   ) WITH (
     tsdb.hypertable,
     tsdb.partition_column = 'ts',
     tsdb.chunk_interval   = '1 day',
     tsdb.segmentby        = 'sensor_id',
     tsdb.orderby          = 'ts DESC'
   );
   CREATE INDEX ON readings (sensor_id, ts DESC);
   ```

2. **Set the chunk interval deliberately.** The default is 7 days. Start at the size where the active chunk with its indexes takes about a quarter of memory, and measure with `chunks_detailed_size('readings')`. A new interval affects only future chunks.
3. **Choose `segmentby`** as the column that queries filter on by equality, with at least some hundreds of rows per value in each chunk. A unique column there ruins compression, because every batch holds one row.
4. **Convert older chunks** with `CALL add_columnstore_policy('readings', after => INTERVAL '7 days')`. Set `after` beyond the point where late data normally arrives. Recent versions create a policy together with the table; to change it, call `remove_columnstore_policy` and add it again.
5. **Build the continuous aggregate**, and store sums and counts rather than averages so that coarser rollups can be derived:

   ```sql
   CREATE MATERIALIZED VIEW readings_hourly
   WITH (timescaledb.continuous) AS
   SELECT time_bucket('1 hour', ts) AS bucket, sensor_id,
          sum(value) AS total, count(value) AS n, max(value) AS peak
   FROM readings GROUP BY 1, 2 WITH NO DATA;

   SELECT add_continuous_aggregate_policy('readings_hourly',
     start_offset => INTERVAL '3 days', end_offset => INTERVAL '1 hour',
     schedule_interval => INTERVAL '30 minutes');
   ```

6. **Add retention last**, with `drop_after` well above `start_offset`: here `add_retention_policy('readings', INTERVAL '30 days')`.

## Pitfalls

- **A refresh that covers dropped chunks deletes the aggregate's history.** The refresh recomputes from raw data that no longer exists, and both jobs report success. Never run a full-range `CALL refresh_continuous_aggregate('readings_hourly', NULL, NULL)` once retention is active.
- **Unique constraints must include the time column.** Global uniqueness of `id` alone is not available.
- **Continuous aggregates do not include the newest data by default** since 2.13. Set `timescaledb.materialized_only = false` for real-time results, and accept the additional scan.
- **Without a time predicate all chunks are scanned.** "Last value per sensor" needs a time bound or a separate latest-value table.
- **Updating rows in columnstore chunks** decompresses batches and can hit a per-transaction limit. For large corrections, convert the chunk back, fix it, and convert again.
- **Rows arriving after the refresh window** never reach the aggregate until you refresh that range manually.
- **Extension updates** need `ALTER EXTENSION timescaledb UPDATE` as the first command in a fresh session (`psql -X`).

## Verify

- `EXPLAIN` of a dashboard query touches the aggregate, or only the chunks in its range.
- Compare an aggregate bucket with a direct computation from raw rows, including a sensor with late data.
- Let retention run in staging, trigger a refresh, and check that buckets older than the retention limit still exist.
- Alert on failures in `timescaledb_information.job_stats`; a stopped policy is otherwise silent.

## References

- [CREATE TABLE for hypertables](https://www.tigerdata.com/docs/reference/timescaledb/hypertables/create_table/)
- [add_columnstore_policy](https://www.tigerdata.com/docs/reference/timescaledb/hypercore/add_columnstore_policy/)
- [Dropping data with continuous aggregates](https://www.tigerdata.com/docs/use-timescale/latest/continuous-aggregates/drop-data)
