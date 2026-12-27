---
name: design-idempotent-batch-pipelines
description: Make batch jobs safe to rerun by fixing the output slice, freezing inputs and choosing an atomic write pattern. Use when a retry doubles rows, when rerunning yesterday gives different numbers, when a Spark INSERT OVERWRITE wiped other partitions, or when a job cannot be restarted after a partial failure. Not for running many historical dates; see backfill-data-pipelines.
license: MIT
metadata:
  subcategory: pipelines
  technologies: spark, sql, airflow
  stage: design
  level: mid
  environment: data warehouse or lakehouse
  tools: sql client, spark
  outputs: write pattern per table, rerun test, slice parameter contract
  related: backfill-data-pipelines, build-incremental-data-loads, author-reliable-airflow-dags, design-idempotent-distributed-operations, build-lakehouse-with-iceberg-or-delta
  version: '1.0'
  provenance: original
---

# Design idempotent batch pipelines

End state: running any job twice for the same slice leaves the same rows as running it once, and a crash at any point leaves either the old slice or the new one visible.

## Workflow

1. **Name the slice.** Every run takes an explicit interval such as `[start, end)` as a parameter. Search the code for `now()`, `current_date`, `CURRENT_TIMESTAMP` and `datetime.today()` used in filters. Each one makes a rerun compute a different slice from the original.
2. **Decide which time defines the slice.** Slicing by load time makes reruns simple. Slicing by event time makes late rows rewrite an older slice, so the job must know which slices it touched.
3. **Freeze the input.** Rereading a mutable operational table tomorrow gives tomorrow's state. Land an immutable raw extract keyed by run, or read a table snapshot by ID, and transform from that.
4. **Pick the write** from the table below.
5. **Remove nondeterminism**: `uuid()`, `rand()`, `row_number()` with ties in the ordering, and `first()` without an order. In Spark a lost executor recomputes a partition, so random keys can differ *within one run*.
6. **Isolate external effects.** Emails, API calls and queue messages need their own key such as `(job, slice, recipient)` recorded before sending.

## Decisions

| Situation | Write pattern | Watch for |
|---|---|---|
| Whole slice is recomputed, engine has transactions | `DELETE` slice + `INSERT` in one transaction | Some warehouses auto-commit each statement unless you open a transaction |
| Whole slice is a partition | Partition overwrite | Empty results, see below |
| Rows arrive for arbitrary old keys | `MERGE` on a unique business key | Rows that disappeared from the source stay behind |
| Plain files, no table format | Write to a run-specific path, then switch a pointer or view | Object-store "rename" is copy plus delete, not atomic |

## Pitfalls

- **Spark's `spark.sql.sources.partitionOverwriteMode` defaults to `STATIC`.** An `INSERT OVERWRITE` with no `PARTITION` clause then deletes every partition, not only the ones in the result. Set `dynamic` on the session or write.
- **Dynamic overwrite does nothing for a slice that now yields zero rows.** Only partitions present in the output are replaced, so the wrong old data survives the correction. Delete the slice explicitly when an empty result is legitimate.
- **`MERGE` hides a shrinking source.** After a fix that filters out bad rows, those rows are still in the target. Use slice replacement, or add a "not matched by source" delete limited to the slice.
- **Dedupe at read time (`SELECT DISTINCT`) masks the fault.** It also removes legitimate repeated rows when there is no natural key.
- **A task that both loads and marks "done" in another system** has a gap between the two. Derive "done" from the data or commit both together.

## Verify

- Run a slice, record `count(*)` and an order-independent checksum of the business columns, run it again, and compare. Exclude audit columns such as `loaded_at`.
- Kill the job during its write stage and query the target. A reader sees the previous complete slice.
- Take a slice, remove one source row, rerun. The row is gone from the target.
- Run slice D again after D+1 has been loaded, and confirm D+1 did not change.

## References

- [Spark SQL configuration, partitionOverwriteMode](https://spark.apache.org/docs/latest/configuration.html#runtime-sql-configuration)
- [Iceberg Spark writes: overwrite behaviour](https://iceberg.apache.org/docs/latest/spark-writes/)
- [Hadoop: committing work to S3](https://hadoop.apache.org/docs/stable/hadoop-aws/tools/hadoop-aws/committers.html)
