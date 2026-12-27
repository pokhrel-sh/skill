---
name: build-incremental-backups-with-restic-or-borg
description: Set up encrypted, deduplicated backups with restic or BorgBackup including consistent sources, retention, checks and rehearsed restores. Use when replacing ad hoc rsync copies, when prune frees no space, every run rereads all files, a repository is locked, or you must choose between restic and Borg. Not for tamper resistance; see design-ransomware-resistant-backups.
license: MIT
metadata:
  subcategory: backup
  technologies: restic, borgbackup
  stage: operate
  level: mid
  environment: linux, macos
  tools: restic, borg, systemd
  outputs: backup job, retention policy, check schedule, restore evidence
  related: design-ransomware-resistant-backups, verify-backups-by-restoring, detect-and-repair-bit-rot, implement-chunk-level-deduplication, run-desktop-background-agents
  version: '1.0'
  provenance: original
---

# Build incremental backups with restic or Borg

End state: scheduled snapshots from consistent sources, a key stored away from the machine, automatic pruning and checking, and a dated record of a successful restore.

## Decisions

| | restic | Borg 1.x |
|---|---|---|
| Destination | S3, B2, Azure, GCS, SFTP, REST server, anything rclone supports | A disk or an SSH host, best with Borg installed on it |
| Several machines in one repository | Yes, with concurrent backups and cross-machine deduplication | Possible, but the exclusive lock and cache resync make one repository per machine the practical choice |
| Windows sources | Yes, with VSS snapshots | No official support |
| Choose when | Object storage or mixed platforms | Linux to Linux over SSH, compact repositories on modest hardware |

## Workflow

1. **Make the source consistent.** Copying live database files gives a backup that may not start. Dump first (`pg_dump -Fc`, `sqlite3 DB ".backup FILE"`), or back up a file system snapshot. Write dumps uncompressed or with `--rsyncable`, so that deduplication works.
2. **Initialise and store the secret elsewhere at once.** Without the passphrase, and for Borg's `keyfile` modes the key file from `borg key export`, the data is unrecoverable. Put it in a password manager and on paper, not only on the machine being protected.
3. **Exclude by intent**: caches, build output, `node_modules`, container layers. Use `--one-file-system` and list the wanted mounts explicitly, so that a network share is not swept in.
4. **Apply retention and reclaim.** They are separate steps in both tools:

   ```bash
   restic forget --keep-daily 14 --keep-weekly 8 --keep-monthly 12 --prune
   borg prune --keep-daily 14 --keep-weekly 8 --keep-monthly 12 "$REPO"
   borg compact "$REPO"
   ```

   Preview with `--dry-run`. Since Borg 1.2, prune without `compact` frees nothing.
5. **Check on two cadences**: structure weekly (`restic check`, `borg check`), and actual data in rotation, such as `restic check --read-data-subset=1/12` with a different first number each month.
6. **Schedule with catch-up and jitter.** A systemd timer with `Persistent=true` runs a job missed while the laptop slept.
7. **Alert on absence.** Send a success ping to a dead-man's-switch monitor. Failure mail does not arrive from a machine that is off.

## Pitfalls

- **Everything reread on each run.** Unstable inodes, common on network and FUSE mounts, defeat the change detection. Use `--ignore-inode` in restic, or `--files-cache=mtime,size` or `ctime,size` in Borg.
- **Changed hostname or path starts a new series.** Retention groups by host and paths in restic, so old groups are never pruned and the parent is not found. Set `--host` explicitly in containers.
- **`restic unlock` or `borg break-lock` as routine.** Remove a lock only after confirming that no other process uses the repository; concurrent maintenance can damage it.
- **Repository full.** Pruning needs working space. Keep a reserve, and in restic use `prune --max-repack-size 0` to delete only packs that are completely unused.
- **Exit code 3 from restic** means that a snapshot was made but some files could not be read. A wrapper that treats it as success hides missing data.
- **Copying a repository as the second copy** also copies damage. Prefer `restic copy` to an independent repository, or a second backup run.

## Verify

- Restore the newest snapshot into an empty directory on a *different* machine with only the stored passphrase, and time it.
- Compare a sample with the source by checksum, and start the database from its restored dump.
- List snapshots after a month: the count matches the retention rule for each host.
- Stop the timer for one interval and confirm that the absence alert fires.

## References

- [restic: removing snapshots](https://restic.readthedocs.io/en/stable/060_forget.html)
- [restic: checking integrity](https://restic.readthedocs.io/en/stable/045_working_with_repos.html)
- [Borg quick start](https://borgbackup.readthedocs.io/en/stable/quickstart.html)
- [borg compact](https://borgbackup.readthedocs.io/en/stable/usage/compact.html)
