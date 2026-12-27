---
name: diagnose-disk-full-incidents
description: Recover a server or database that ran out of disk without losing data, find what consumed it, and prevent a repeat. Use on "No space left on device" or ENOSPC, when df says full but du finds nothing, when df shows free space yet writes fail, or when PostgreSQL stops because pg_wal filled the volume. Not for planned clean-up of a workstation or build host; see audit-disk-usage-and-reclaim-space.
license: MIT
metadata:
  subcategory: diagnosis
  technologies: linux, docker, postgresql, mysql
  stage: debug
  level: mid
  environment: linux
  tools: df, du, lsof, journalctl
  outputs: restored writes, space consumer, retention and alert changes
  related: audit-disk-usage-and-reclaim-space, reduce-log-storage-volume, diagnose-disk-io-bottlenecks, tune-postgresql-autovacuum-and-bloat, diagnose-file-descriptor-exhaustion
  version: '1.0'
  provenance: original
---

# Diagnose disk full incidents

End state: writes restored using space that was certainly safe to free, the consumer identified by growth rate, and a cap in place where there was none.

## Workflow

1. **Identify which limit was hit.**

   ```bash
   df -hT "$TARGET_PATH"
   df -i "$TARGET_PATH"
   findmnt -T "$TARGET_PATH"
   ```

   Free bytes with 100% of inodes used means millions of tiny files, typically sessions, mail queue or cache fragments. If both look fine, check for quotas, a read-only remount after an I/O error (`dmesg`), or the inotify case below.
2. **Buy time safely**, from lowest risk up:
   - `journalctl --vacuum-size=500M`
   - package caches; unused images with `docker image prune` after reviewing `docker system df`
   - rotated, compressed logs, after copying them away if needed for the investigation
   - grow the volume. Cloud block volumes extend online; then `growpart` and `resize2fs` or `xfs_growfs`
   - on ext4, `tune2fs -m 1 $DEVICE` releases part of the 5% reserved for root
3. **Find the consumer**, staying on a single filesystem:

   ```bash
   sudo du -xh --max-depth=2 "$MOUNT_POINT" 2>/dev/null | sort -rh | head -20
   sudo find "$MOUNT_POINT" -xdev -type f -size +500M -mmin -1440 -exec ls -lh {} +
   ```

4. **If `du` totals less than `df`**, there are two explanations:
   - Deleted files still held open: `sudo lsof -nP +L1`. Restart the holder, or empty the file in place with `sudo truncate -s 0 /proc/$PID/fd/$FD` once you are sure it is a log.
   - Files hidden under a mount point, written before the volume was mounted. Expose them with `sudo mount --bind / /mnt/rootonly` and run `du` there.
5. **Compute growth rate** to confirm cause: compare sizes ten minutes apart. The largest directory is often old and innocent.
6. **Add the missing bound**: log rotation, retention, a separate volume for logs and data.

## Databases

- **Never delete files from `pg_wal` or a MySQL data directory by hand.** The database will not start or will be corrupt.
- PostgreSQL retains WAL for a failing `archive_command`, for inactive replication slots or for `wal_keep_size`. Look for the culprit:

  ```sql
  SELECT slot_name, active, pg_size_pretty(pg_wal_lsn_diff(pg_current_wal_lsn(), restart_lsn)) AS retained
  FROM pg_replication_slots ORDER BY pg_wal_lsn_diff(pg_current_wal_lsn(), restart_lsn) DESC;
  ```

  Dropping an abandoned slot frees space at the next checkpoint, and forces its consumer to resynchronise. `max_slot_wal_keep_size` caps it for the future.
- MySQL: `PURGE BINARY LOGS BEFORE '2026-01-01 00:00:00'`, after confirming replicas have read past that point.
- `DELETE` does not return space to the filesystem, and `VACUUM FULL` needs room for a second copy of the table. `TRUNCATE` or dropping a partition frees it at once.

## Pitfalls

- **ENOSPC with free disk** also comes from `inotify_add_watch` when `fs.inotify.max_user_watches` is exhausted.
- **`rm` on a live log** frees nothing until the writer closes it. Truncate instead.
- **Docker's `json-file` driver does not rotate by default.** Set `max-size` and `max-file`; existing containers need re-creating to pick it up.
- **`docker system prune --volumes`** in a hurry removes unattached volumes that might hold the only copy of something.
- **Restart before freeing space** can leave a database unable to complete recovery, which itself writes.

## Verify

- Usage is below 80%, and `predict_linear(node_filesystem_avail_bytes{mountpoint="/data"}[6h], 4*86400) > 0`.
- Write, fsync and delete a file as the service user, not root, since root can use the reserved blocks.
- Alert on projected time to full as well as on percentage and on inodes, and test it by filling a scratch volume.
- Database: recovery finished without error, replicas streaming, and a fresh backup completed.

## References

- [PostgreSQL: monitoring disk usage and disk full failure](https://www.postgresql.org/docs/current/diskusage.html)
- [lsof(8)](https://man7.org/linux/man-pages/man8/lsof.8.html)
- [Docker json-file logging driver](https://docs.docker.com/engine/logging/drivers/json-file/)
