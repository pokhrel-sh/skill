---
name: partition-and-cluster-datasets
description: Lay out analytical tables by partition and cluster keys taken from the query log so scans prune, in BigQuery, Snowflake, Iceberg, Delta and Hive-style lakes. Use when a query scans the full table despite a date filter, when a table has thousands of tiny partitions, when BigQuery bytes billed are high, or when choosing Z-order, liquid clustering or bucketing. Not for OLTP tables; see partition-large-postgresql-tables.
license: MIT
metadata:
  subcategory: storage
  technologies: bigquery, snowflake, iceberg, delta lake, spark
  stage: optimize
  level: mid
  environment: data warehouse or lakehouse
  tools: warehouse query history, explain
  outputs: layout decision, scanned bytes before and after, partition filter guard
  related: compact-and-maintain-table-formats, build-lakehouse-with-iceberg-or-delta, fix-spark-data-skew, partition-large-postgresql-tables, design-clickhouse-tables-and-ingestion
  version: '1.0'
  provenance: original
---

# Partition and cluster datasets

End state: the most expensive queries read a small, measured part of the table, and partitions are big enough that metadata is not the new bottleneck.

## Workflow

1. **Rank real queries by bytes scanned** over the last 30 days and note their filter and join columns. Design for those, not for the table's natural hierarchy.
2. **Check that pruning is possible at all.** A function around the column often defeats it. Rewrite `WHERE date(ts) = '2026-01-05'` as a range on `ts` when the engine cannot see through the function.
3. **Partition on one low-cardinality column used in nearly every query**, usually a date. Aim for at least about 1 GB per partition. If days are smaller, use months, or do not partition.
4. **Cluster on the next filters**, in order of how often they appear.
5. **Rewrite existing data.** Changing a layout normally affects new writes only.
6. **Guard it**: in BigQuery set `require_partition_filter = TRUE`.

## Engine rules

| Engine | Know this |
|---|---|
| BigQuery | At most 10,000 partitions per table, which is 27 years of days but 13 months of hours. Four clustering columns, and filters must include the first ones in order |
| Snowflake | No user partitions. A clustering key pays off for tables of several TB. Use at most 3-4 columns, lowest cardinality first, and truncate timestamps to a day. Under Optima Clustering the billing model differs, so check which one the account has |
| Iceberg | Declare transforms such as `day(ts)` or `bucket(64, id)`. Queries filter on `ts` itself and prune |
| Delta | Liquid clustering takes up to four columns, cannot be combined with partitions or Z-order, and needs `OPTIMIZE t FULL` after changing keys |
| Hive-style folders | Queries must filter on the folder column. A filter on the original timestamp reads everything |

## Pitfalls

- **Partitioning by a high-cardinality ID** creates millions of small files. Use bucketing or clustering.
- **BigQuery's dry-run estimate ignores clustering.** It shows the upper bound, so a good clustering key looks useless until you compare the billed bytes of real runs.
- **Dynamic filters.** `WHERE day = (SELECT max(day) FROM t)` does not prune partitions in BigQuery. Resolve the value first.
- **UTC partitions and local-time reports.** A report for one local day touches two partitions. Filter on both, or the edges are missing.
- **Clustering columns without statistics do nothing.** Delta collects them for the first 32 columns by default, so a key in position 40 must be moved or added to the statistics settings.
- **Mostly sorted data becomes unsorted by updates.** Snowflake reclusters in the background and bills for it. Watch that cost on tables with frequent random merges.
- **Partitioned by load date, queried by event date** prunes nothing. Add the event date as a clustering column, whose min and max values correlate with load date.

## Verify

- Bytes or partitions scanned, before and after, for the top ten queries: `total_bytes_billed` in BigQuery job metadata, "Partitions scanned" in Snowflake's profile, `numFiles` or skipped files in the Spark scan node.
- Median and minimum partition size, and total count projected three years ahead against the limit.
- In Snowflake, compare `SYSTEM$CLUSTERING_INFORMATION('t', '(col)')` average depth before and a week after.
- Load time and maintenance cost have not consumed the saving.

## References

- [BigQuery partitioned tables](https://docs.cloud.google.com/bigquery/docs/partitioned-tables)
- [BigQuery clustered tables](https://docs.cloud.google.com/bigquery/docs/clustered-tables)
- [Snowflake clustering keys](https://docs.snowflake.com/en/user-guide/tables-clustering-keys)
- [Delta liquid clustering](https://docs.delta.io/delta-clustering/)
