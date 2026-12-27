---
name: fix-spark-data-skew
description: Find and remove Spark data skew in joins, aggregations and windows with the Spark UI, adaptive execution limits, null handling and salting. Use when one task runs for an hour while the rest finish in seconds, when a stage hangs at 199/200, when a single executor dies with OutOfMemoryError, or when AQE skew join does nothing. Not for general memory sizing; see tune-spark-shuffles-and-memory.
license: MIT
metadata:
  subcategory: spark
  technologies: spark, python, sql
  stage: debug
  level: senior
  environment: spark
  tools: spark ui
  outputs: hot key report, chosen fix, before and after task distribution
  related: tune-spark-shuffles-and-memory, partition-and-cluster-datasets, design-idempotent-batch-pipelines, read-postgresql-query-plans
  version: '1.0'
  provenance: original
---

# Fix Spark data skew

End state: in the slow stage the longest task is within a few times the median, and output is unchanged.

## Workflow

1. In the Spark UI open the slow stage's summary metrics. Compare **max with median** for *Shuffle Read Size* and *Duration*.
   - Both high: real skew. Continue.
   - Duration high, read size even: not skew. Look for a slow node, an expensive UDF on some rows, or a join that multiplies rows.
2. Find the keys, on both sides of the join:

   ```sql
   SELECT customer_id, count(*) AS n
   FROM events GROUP BY customer_id ORDER BY n DESC LIMIT 20;
   ```

   The usual winners are NULL, empty string, 0, -1, "unknown", a test account and one very large customer.
3. Multiply the counts of the same key on both sides. A key with 10,000 rows on each side makes 100 million output rows. That is a wrong join condition, not something to salt.
4. Choose the cheapest fix from the table below. Try them in the listed order: remove the key, avoid the shuffle, let AQE split it, and salt only as the last step.
5. Rerun on the same input and compare the stage's task distribution.

## Decisions

| Case | Fix |
|---|---|
| Hot key is a placeholder that cannot match | Filter it out for an inner join. For an outer join, process those rows separately and `unionByName` |
| Outer join with NULL keys, Spark 4.3+ | `spark.sql.shuffle.spreadNullJoinKeys.enabled=true` (off by default) |
| The other side fits in memory after filtering | `broadcast()` hint. No shuffle means no skew |
| Join between two large tables with real hot keys | AQE skew join first, salting if it does not apply |
| `GROUP BY` with a hot key | Two-stage aggregation with a salt |
| `PARTITION BY` window on a hot key | Add a time bucket to the partition, or rewrite as an aggregation |

## Why AQE did not help

Adaptive skew join is on by default, but a partition must be **both** over 256 MB **and** over 5 times the median. Check these reasons in order:

- Sizes are *compressed shuffle* sizes. A 150 MB partition that expands to 3 GB is not considered skewed. Lower `spark.sql.adaptive.skewJoin.skewedPartitionThresholdInBytes`, and keep it above the advisory partition size.
- The rule covers joins, not aggregations or windows.
- It is skipped if splitting would add another shuffle, for example when a later step reuses the partitioning. `spark.sql.adaptive.forceOptimizeSkewedJoin=true` accepts the extra shuffle.
- A full outer join cannot be split, and a left join only splits the left side.

When it works, the final plan shows `SortMergeJoin(skew=true)`.

## Salt a join

```python
from pyspark.sql import functions as F

SALTS = 32
left = big.withColumn("salt", F.pmod(F.xxhash64("event_id"), F.lit(SALTS)))
right = dim.withColumn("salt", F.explode(F.sequence(F.lit(0), F.lit(SALTS - 1))))
joined = left.join(right, ["customer_id", "salt"]).drop("salt")
```

Derive the salt from a column with many values, not from `rand()`. After an executor loss Spark recomputes some partitions, and a new random salt can duplicate or drop rows. Salting copies the other side `SALTS` times, so restrict it to the hot keys when that side is large.

## Pitfalls

- **More shuffle partitions do not split one key.** They help only when several medium keys share a partition.
- **`countDistinct` cannot be salted by summing partial results.** Salt by a hash of the distinct column instead, so that each value belongs to one salt.
- **`collect_list` on a hot key** builds one giant row and fails whatever the salt. Limit or restructure it.
- **`repartition("customer_id")` before the join** creates the skew earlier and blocks AQE.

## Verify

- Same row count and same sums per key as the unsalted query on a sample that includes the hot key.
- Max-to-median ratio for the stage before and after, taken from the UI at equal input size.
- *Spill (Disk)* on the longest task drops.
- Add a scheduled check of the top key's share, since skew returns as the largest customer grows.

## References

- [Spark SQL tuning: optimizing skew join](https://spark.apache.org/docs/latest/sql-performance-tuning.html#optimizing-skew-join)
- [Spark SQL configuration](https://spark.apache.org/docs/latest/configuration.html#runtime-sql-configuration)
