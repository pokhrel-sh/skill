---
name: move-large-datasets-between-stores
description: Move terabytes or millions of objects between disks, clouds and buckets with a manifest, resumable copy, independent verification and a controlled cutover. Use when planning an S3 to GCS or on-premises to cloud transfer, when rclone or aws s3 sync takes days or restarts, when checksums do not match across providers, or when asked whether it is safe to delete the source.
license: MIT
metadata:
  subcategory: systems
  technologies: rclone, aws s3, gcs, rsync
  stage: migrate
  level: senior
  environment: cloud, linux
  tools: rclone, aws cli, rsync
  outputs: transfer estimate, manifest, copy and verify logs, cutover and deletion decision
  related: plan-large-scale-migrations, design-object-storage-keys-and-lifecycles, choose-archive-formats, detect-and-repair-bit-rot
  version: '1.0'
  provenance: original
---

# Move large datasets between stores

End state: every source object appears in a manifest with a matching independent check at the destination, the application reads from the new store, and the source is still intact and read-only.

## Workflow

1. **Profile the source**: total bytes, object count, size histogram, largest object, change rate per day, longest name, and names that differ only by case. Count matters more than bytes for small files.
2. **Estimate both limits.** Bytes: 100 TB at a sustained 1 Gbit/s is about 9.3 days. Objects: count divided by achieved objects per second. Measure on a 1% sample that keeps the size mixture. If the estimate exceeds your window, compare an offline transfer device or a provider-side transfer service.
3. **Price it before starting**: egress, a request per object, retrieval fees when the source is in an archive class, and double storage during the overlap.
4. **Write a manifest at the source**: key, size, modification time, SHA-256 or another strong hash. Hash close to the disk and not over the network. This document outlives the tools.
5. **Copy in passes.** The first pass takes the bulk while the source is live, and further passes take changes until one finishes within your freeze window.

   ```bash
   rclone copy "$SRC" "$DST" --transfers 32 --checkers 64 --fast-list \
     --log-file pass1.log --log-level INFO --stats 1m
   ```

   Use `copy`, not `sync`, until cutover. `sync` deletes at the destination, so a wrong or unmounted source path empties it. When you do need it, start with `--dry-run` and set `--max-delete` and `--backup-dir`.
6. **Freeze writers, run the last pass, verify, then switch reads** through configuration, so that switching back needs no deployment.
7. **Keep the source read-only** for an agreed period, and give deletion its own approval and date.

## Pitfalls

- **ETags are not content hashes** for multipart or KMS-encrypted objects. They depend on part size, so the same file uploaded twice can differ. Use the stored SHA-256 or CRC64NVME, or hash the content.
- **Size-only comparison** misses corruption and in-place edits of equal length. It is a progress indicator and not a verification.
- **Packing small files** into archives speeds up transfer by an order of magnitude, but the destination layout must then be unpacked there or accepted by readers.
- **Metadata does not travel by itself**: POSIX modes, ACLs, tags, content type, cache headers, object versions and legal holds. List what you need and check a sample of each.
- **Parallelism beyond the source's ability.** A NAS with spinning disks slows down as concurrency rises. Increase in steps and stop when throughput flattens.
- **Expiring credentials** kill week-long jobs overnight. Use refreshable roles, and alert when the transfer rate is zero.
- **Case-insensitive or Unicode-normalising destinations** merge distinct names; find collisions in the manifest beforehand.

## Verify

- `rclone check "$SRC" "$DST" --one-way --combined report.txt` gives no `+` (missing at the destination), `*` (different) or `!` (unreadable) lines. Add `--download` where the two sides share no hash type.
- Recompute hashes at the destination for a random sample, plus all objects above a size you choose, using a different tool from the one that copied.
- Compare counts and bytes by top-level prefix with the manifest, including zero-byte objects.
- Run the application's own read path against the new store for a full business cycle before the source is touched.

## References

- [rclone check](https://rclone.org/commands/rclone_check/)
- [rclone S3 backend: modification times and hashes](https://rclone.org/s3/)
- [Checking object integrity in S3](https://docs.aws.amazon.com/AmazonS3/latest/userguide/checking-object-integrity.html)
