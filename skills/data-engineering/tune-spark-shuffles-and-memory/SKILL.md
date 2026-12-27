---
name: tune-spark-shuffles-and-memory
description: Size Spark partitions, executors and memory regions from observed spill, GC and shuffle figures instead of guesses. Use on "Container killed ... exceeding memory limits", exit code 137, "Java heap space", FetchFailedException, heavy spill, thousands of tiny output tasks, or a job that got slower on a bigger cluster. Not for one straggling task; see fix-spark-data-skew.
license: MIT
metadata:
  subcategory: spark
  technologies: spark
  stage: optimize
  level: senior
  environment: spark
  tools: spark ui, spark-submit
  outputs: bottleneck diagnosis, executor and shuffle settings, measured comparison
  related: fix-spark-data-skew, partition-and-cluster-datasets, choose-data-serialization-formats, diagnose-kubernetes-memory-pressure
  version: '1.0'
  provenance: original
---

# Tune Spark shuffles and memory

End state: the job runs without killed executors, spill is small or absent in the largest stage, and the settings are justified by numbers from the UI. Defaults here match Spark 4.x.

## Workflow

1. **Reduce data before tuning.** In the SQL tab look at the scan nodes: are partition filters and pushed filters present, and are only needed columns read? A missing filter beats any setting below.
2. **Remove shuffles.** Use broadcast for small sides, and pre-aggregate before joins. The automatic limit is 10 MB based on *estimated* size, so a filtered or computed table may be far smaller than Spark believes. Hint it.
3. **Set the shuffle partition count.** Take the largest shuffle stage's bytes and aim for about 100-200 MB per task:
   - AQE merges small partitions but never makes more than it started with (skew joins aside), so 200 is an upper limit. For a 1 TB shuffle set `spark.sql.adaptive.coalescePartitions.initialPartitionNum` or `spark.sql.shuffle.partitions` to several thousand and let AQE reduce it.
4. **Then size executors.** Start at 4-5 cores. Memory per task is the execution region divided by the cores in use, so *fewer cores* gives each task more memory without a larger container.
5. **Change one thing, rerun on the same input, record.**

## Read the failure

| Message | Region | Action |
|---|---|---|
| `Container killed ... exceeding memory limits`, exit 137 | Outside the heap | Raise `spark.executor.memoryOverhead`. Raising `spark.executor.memory` alone does little |
| Same, with PySpark or pandas UDFs | Python workers, which count as overhead | Raise overhead, lower `spark.sql.execution.arrow.maxRecordsPerBatch`, or set `spark.executor.pyspark.memory` |
| `Java heap space` in a task | Execution or user memory | More partitions, fewer cores, check skew |
| `Java heap space` on the driver | `collect`, broadcast build, too many tasks | Remove the collect. Broadcast tables pass through the driver |
| `FetchFailedException` | A lost executor, not the network | Look for the executor's own death earlier in the log |

The unified region is `(heap - 300 MB) x 0.6`. On an 8 GB heap that is about 4.6 GB, of which cached data can protect half from eviction. Overhead is 10% of executor memory by default, and 40% for non-JVM jobs on Kubernetes.

## Pitfalls

- **AQE ignores the advisory size by default.** `spark.sql.adaptive.coalescePartitions.parallelismFirst` is `true`, which favours many small tasks and small files. Set it to `false` on shared clusters, and the 64 MB target is honoured.
- **`Spill (Memory)` and `Spill (Disk)` are the same data** measured deserialised and compressed. Do not add them. The disk figure is the I/O cost.
- **Caching that is not reused** takes memory from execution and causes spill. Check the Storage tab for fractions below 100%.
- **Dynamic allocation can remove executors that hold shuffle files** when neither shuffle tracking nor an external shuffle service is active, which leads to recomputed stages. On spot nodes also enable decommissioning.
- **`coalesce(1)` before a write** pulls the parallelism of the entire upstream stage down to one task. Use `repartition(1)`, which adds a shuffle but keeps the upstream wide.
- **Very large heaps cost GC pauses.** If GC time exceeds about 10% of task time, prefer more, smaller executors.

## Verify

- Compare against the baseline in the event log: wall time, total task time, shuffle bytes, disk spill, GC share. Lower wall time with much higher task time means you only bought more machines.
- The largest stage has no failed attempts in three consecutive runs, including one at peak data volume.
- Output file sizes are close to the table's target. If not, fix the final write stage.

## References

- [Spark tuning guide: memory management](https://spark.apache.org/docs/latest/tuning.html#memory-management-overview)
- [Adaptive query execution](https://spark.apache.org/docs/latest/sql-performance-tuning.html#adaptive-query-execution)
- [Spark configuration](https://spark.apache.org/docs/latest/configuration.html)
