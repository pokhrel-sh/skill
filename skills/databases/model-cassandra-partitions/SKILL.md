---
name: model-cassandra-partitions
description: Design Cassandra or ScyllaDB tables query-first with bounded partitions, correct clustering and few tombstones. Use when a query demands ALLOW FILTERING, when "Scanned over 100001 tombstones" or large partition warnings appear, when read latency rises as partitions grow, or when modelling time series and feeds. Not for DynamoDB key design; see design-dynamodb-single-table.
license: MIT
metadata:
  subcategory: nosql
  technologies: cassandra, scylladb
  stage: design
  level: senior
  environment: any
  tools: cqlsh, nodetool
  outputs: table per query, bucket calculation, compaction choice, tombstone review
  related: design-dynamodb-single-table, store-time-series-with-timescaledb, choose-database-engine, handle-replication-lag-in-applications
  version: '1.0'
  provenance: original
---

# Model Cassandra partitions

End state: each query reads one partition or a small fixed set, partition size has a calculated ceiling, and deletes do not accumulate in the read path.

## Workflow

1. **Write the queries first**, each with its filter columns, order and page size. Equality columns form the partition key, and range and order columns form the clustering key. One table per query is normal; there are no joins.
2. **Calculate partition size**: rows per partition times average row bytes. Aim for below about 100 MB and 100,000 rows. If time makes it unbounded, add a bucket:

   ```sql
   CREATE TABLE readings_by_device (
     device_id uuid,
     day       date,
     ts        timestamp,
     value     double,
     PRIMARY KEY ((device_id, day), ts)
   ) WITH CLUSTERING ORDER BY (ts DESC)
     AND compaction = {'class': 'TimeWindowCompactionStrategy',
                       'compaction_window_unit': 'DAYS', 'compaction_window_size': 1}
     AND default_time_to_live = 7776000;
   ```

   Size the bucket for the busiest device, not for the average one.
3. **Make the reader compute the buckets** for its range and query them concurrently, asynchronously, one per partition. `IN` across many partitions puts all the work on one coordinator.
4. **Choose consistency per operation.** `LOCAL_QUORUM` for both reads and writes gives read-your-writes within a data centre at replication factor 3.
5. **Keep duplicate tables in step** with a logged batch only when the rows must eventually agree. Batches are not a bulk-loading optimisation; group unlogged batches by partition only.
6. **Review deletes** before launch, as described below.

## Decisions

| Need | Choice |
|---|---|
| Time-ordered data with a uniform TTL | `TimeWindowCompactionStrategy`; 20-30 windows over the TTL |
| Extra filter on low-volume queries, Cassandra 5.0+ | Storage-attached index (SAI), ideally with the partition key also given |
| Uniqueness or compare-and-set | Lightweight transaction (`IF NOT EXISTS`), accepting several round trips |
| Queue semantics | A different system |

## Tombstones

A delete writes a marker which stays for `gc_grace_seconds` (10 days by default) and must be read past. A query warns at 1,000 and **fails at 100,000** tombstones.

- Queues and "current state" tables that delete from the head scan their own graveyard.
- **Binding `null` in an INSERT writes a tombstone.** Leave the value unset in the driver instead.
- Overwriting an entire non-frozen collection writes a range tombstone each time. Append, or use a `frozen` type.
- Deleting one whole partition costs one marker; deleting its rows costs one each.

## Pitfalls

- **`ALLOW FILTERING` works on a laptop** and scans the whole cluster in production. Treat it as a missing table.
- **Lowering `gc_grace_seconds` below the repair interval** resurrects deleted rows when a node returns.
- **Out-of-order writes and explicit deletes undermine time windows**, because old and new data then share SSTables that cannot be dropped whole.
- **Mixing lightweight transactions with ordinary writes** to the same row gives undefined ordering between them.
- **Last write wins by timestamp**, so clock skew between clients silently discards newer data.
- **`COUNT(*)` reads the full partition or table.** Keep counts elsewhere.

## Verify

- `nodetool tablehistograms KEYSPACE TABLE`: check the 99th percentile and maximum of partition size, and cells per partition.
- Run queries with `TRACING ON` in `cqlsh`, and look for one partition touched and few tombstone cells read.
- Load the busiest realistic key for a simulated full bucket period, then test latency at both ends of the partition.

## References

- [Cassandra data modeling](https://cassandra.apache.org/doc/latest/cassandra/developing/data-modeling/index.html)
- [Tombstones and compaction](https://cassandra.apache.org/doc/latest/cassandra/managing/operating/compaction/tombstones.html)
- [Storage-attached indexing](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/indexing/sai/sai-overview.html)
