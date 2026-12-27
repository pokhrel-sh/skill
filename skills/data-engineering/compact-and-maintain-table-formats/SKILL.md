---
name: compact-and-maintain-table-formats
description: Schedule compaction, snapshot expiry, orphan cleanup and physical erasure for Iceberg and Delta tables in a safe order. Use when queries slow down from small files, when storage keeps growing after deletes, when planning takes longer than scanning, when VACUUM breaks readers, or when erased personal data must really leave the bucket.
license: MIT
metadata:
  subcategory: storage
  technologies: iceberg, delta lake, spark
  stage: maintain
  level: senior
  environment: object storage lakehouse
  tools: spark sql
  outputs: maintenance schedule, retention policy, file health report
  related: build-lakehouse-with-iceberg-or-delta, partition-and-cluster-datasets, design-data-retention-and-archival, backfill-data-pipelines, minimize-and-classify-personal-data
  version: '1.0'
  provenance: original
---

# Compact and maintain table formats

End state: file sizes, delete files and snapshot count stay inside stated limits, and storage matches live data plus the retention you chose. Checked against Iceberg 1.12 and Delta 4.x.

## Workflow

1. **Measure first**, per partition:

   ```sql
   SELECT partition, count(*) AS files,
          avg(file_size_in_bytes) / 1048576 AS avg_mb
   FROM cat.db.events.files
   WHERE content = 0
   GROUP BY partition ORDER BY files DESC LIMIT 20;
   ```

2. **Fix the writer** if new partitions are bad on arrival. Longer checkpoint intervals in Flink, or `write.distribution-mode=hash`, cost less than compacting forever.
3. **Compact closed partitions only**, leaving out the one being written:

   ```sql
   CALL cat.system.rewrite_data_files(
     table => 'db.events',
     where => 'event_date < "2026-01-15"',
     options => map('partial-progress.enabled', 'true',
                    'delete-file-threshold', '3',
                    'remove-dangling-deletes', 'true'));
   ```

4. **Expire snapshots.** Compaction *adds* storage until the old files' snapshots expire.
5. **Remove orphans** weekly or monthly, always with `dry_run => true` first.
6. **Rewrite manifests** if planning is slow and data files are already healthy.

## Defaults worth knowing

| Item | Iceberg | Delta |
|---|---|---|
| Runs automatically | No | `VACUUM` never. Auto compaction is opt-in |
| History kept | `expire_snapshots` keeps 5 days | 7 days for removed files, 30 days for the log |
| Orphan or unreferenced files | Older than 3 days | Covered by a full `VACUUM` |
| Files considered too small | Under 75% of the 512 MB target | Controlled by `OPTIMIZE` settings |

## Pitfalls

- **Orphan cleanup with a short interval destroys running writes.** Files from an uncommitted job look like orphans. Keep the interval above your longest job. Also confirm that path schemes match (`s3://` and `s3a://`); mismatches raise an error by default, and choosing `DELETE` to silence it can remove live files.
- **Tags and branches never expire by default**, so one forgotten tag keeps every file it references. Set `history.expire.max-ref-age-ms` or audit the `refs` table.
- **Metadata files pile up on streaming tables.** Set `write.metadata.delete-after-commit.enabled=true` early. Files already dropped from the log need orphan cleanup.
- **`VACUUM ... RETAIN 0 HOURS`** requires disabling a safety check, and it breaks active readers and streams that are behind.
- **An erasure request is not complete after `DELETE`.** Rows remain in older snapshots, and with merge-on-read or deletion vectors in the current files too. The order is: delete, rewrite the affected files (`rewrite_data_files`, or `REORG TABLE t APPLY (PURGE)` in Delta), expire, then vacuum. Bucket versioning may hold a further copy.
- **Compaction conflicts with merges** on the same partitions. Partial progress saves the groups that succeeded.

## Verify

- Repeat the query from step 1. Average size is near the target, and the slow query's planning time is lower.
- Bucket size falls after expiry, not merely the table's reported size.
- The slowest consumer still reads: compare its lag with the retention period.
- For an erasure, search the underlying files, including noncurrent object versions, for the key.

## References

- [Iceberg maintenance](https://iceberg.apache.org/docs/latest/maintenance/)
- [Iceberg Spark procedures](https://iceberg.apache.org/docs/latest/spark-procedures/#rewrite_data_files)
- [Delta table utility commands](https://docs.delta.io/delta-utility/)
- [Delta deletion vectors](https://docs.delta.io/delta-deletion-vectors/)
