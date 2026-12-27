---
name: build-lakehouse-with-iceberg-or-delta
description: Choose and set up Apache Iceberg or Delta Lake tables with a catalog, safe concurrent commits, a row-level update mode and staged publishing. Use when picking a table format, when two Spark clusters corrupt a Delta table on S3, on CommitFailedException, when MERGE rewrites too much data, or when Trino, Spark and Flink must share tables. Not for routine upkeep; see compact-and-maintain-table-formats.
license: MIT
metadata:
  subcategory: storage
  technologies: iceberg, delta lake, spark
  stage: design
  level: senior
  environment: object storage lakehouse
  tools: spark sql
  outputs: format and catalog decision, table defaults, concurrency test
  related: compact-and-maintain-table-formats, partition-and-cluster-datasets, evolve-dataset-schemas, choose-data-serialization-formats, design-idempotent-batch-pipelines
  version: '1.0'
  provenance: original
---

# Build a lakehouse with Iceberg or Delta

End state: several engines read and write the same tables, a failed job never exposes partial data, and the choice of format is supported by a test with your real engines.

## Workflow

1. **List every engine with its version and whether it reads, writes or deletes.** Support for reading does not imply support for row-level deletes or the newest format version. This list decides more than any feature comparison.
2. **Choose the catalog before the format.** The catalog performs the atomic commit and usually the access control, and it is harder to replace than the files.
3. **Test the hardest combination first**: engine A runs `MERGE` while engine B appends, then engine C reads.
4. **Set table defaults** for file size, update mode and retention, in code.
5. **Layer the data**: raw append-only, cleaned with keys, published models. Only published tables carry a promise to consumers.
6. **Publish after checks.** With Iceberg, write to a branch, validate, then fast-forward:

   ```sql
   ALTER TABLE cat.sales.orders CREATE BRANCH audit;
   INSERT INTO cat.sales.orders.branch_audit SELECT * FROM staged_orders;
   -- run checks against cat.sales.orders.branch_audit
   CALL cat.system.fast_forward('sales.orders', 'main', 'audit');
   ```

## Decisions

| Condition | Lean towards |
|---|---|
| Several independent engines write | Iceberg with a REST catalog |
| Mostly Spark or Databricks | Delta |
| Partition scheme will change with growth | Iceberg, partition evolution without rewriting; or Delta with clustering |
| Existing tables work | Keep them. Expose the other format's metadata before considering migration |

**Update mode.** Iceberg defaults to `copy-on-write` for delete, update and merge: slow writes, fast reads. Use `merge-on-read` when small updates touch many files, and only with scheduled compaction, because each read must apply the accumulated deletes.

## Pitfalls

- **Delta on S3 with writers on different clusters can lose data.** Open-source Delta's default S3 log store guarantees one Spark *driver*, not one table. Configure the DynamoDB-based multi-cluster log store, or route writes through one cluster or a catalog that coordinates commits.
- **Iceberg's Hadoop (path-based) catalog on object storage** depends on an atomic rename that object stores lack. Do not use it for concurrent writers.
- **Commit conflicts are data conflicts, not flakiness.** Appends usually retry cleanly. Two merges over the same files under the default `serializable` isolation do not. Narrow each merge with a partition predicate in the `ON` clause, or serialise the jobs.
- **Raising the format version is one-way.** Iceberg tables default to v2. v3 adds deletion vectors and default values, but one older reader in the list from step 1 is enough to block it.
- **Moving or copying the table directory breaks it.** Iceberg metadata holds absolute paths. Use `rewrite_table_path` or a migration procedure.
- **Editing files directly in the bucket**, including lifecycle rules that expire "old" objects, deletes live data.

## Verify

- Run two concurrent writers for ten minutes. Final counts equal the sum of the successful commits.
- Kill a writer mid-job. Readers see no change, and the leftover files appear only as orphans.
- Every listed engine returns the same count and checksum after an update and a delete.
- Time travel to a snapshot from before a bad write works, and the retention period is known.

## References

- [Iceberg Spark writes](https://iceberg.apache.org/docs/latest/spark-writes/)
- [Iceberg branching and tagging](https://iceberg.apache.org/docs/latest/branching/)
- [Delta Lake storage configuration for S3](https://docs.delta.io/delta-storage/)
- [Delta Lake concurrency control](https://docs.delta.io/concurrency-control/)
