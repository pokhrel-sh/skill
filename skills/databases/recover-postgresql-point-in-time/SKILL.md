---
name: recover-postgresql-point-in-time
description: Restore PostgreSQL to a moment before a mistake using a base backup and archived WAL, and set up the archiving that makes it possible. Use when someone dropped a table or ran DELETE without WHERE, when "recovery ended before configured recovery target was reached" appears, or when configuring archive_command, pgBackRest or a recovery target. Not for routine restore drills; see verify-backups-by-restoring.
license: MIT
metadata:
  subcategory: postgresql
  technologies: postgresql, pgbackrest
  stage: operate
  level: senior
  environment: linux
  tools: pgbackrest, pg_waldump, psql
  outputs: recovered instance, extracted data, archiving configuration, incident notes
  related: verify-backups-by-restoring, fail-over-database-replicas, lead-major-incident-recovery, design-cloud-backup-strategy
  version: '1.0'
  provenance: original
---

# Recover PostgreSQL to a point in time

End state: a separate instance holds the data as it was just before the mistake, the lost rows are back in production or production has been replaced, and the original files are untouched.

## Workflow

### First ten minutes

1. **Do not restore over production.** Recover into a new instance. Most incidents need one table copied back, not a full rewind that discards everyone's later writes.
2. Stop the source of damage. If a table was dropped, no more WAL is needed than exists now, so force the current segment out: `SELECT pg_switch_wal()`. Confirm its arrival with `pg_stat_archiver.last_archived_wal`.
3. Suspend backup expiry so that retention does not remove the backup you need.
4. Check for a delayed replica (`recovery_min_apply_delay`). Pausing replay there with `pg_wal_replay_pause()` is faster than any restore.

### Find the target

Prefer a transaction ID to a guessed time. Find the damaging transaction in the archived WAL around the incident:

```bash
pg_waldump --rmgr=Transaction --start="$START_LSN" --end="$END_LSN" --path="$WAL_DIR" | grep COMMIT
```

For a mass delete, look for the transaction with the large run of `Heap ... DELETE` records. Then use `recovery_target_xid` with `recovery_target_inclusive = off`, which stops immediately before that commit.

### Restore

With pgBackRest, into an empty data directory on another host:

```bash
pgbackrest --stanza=main --type=time \
  --target="2026-05-14 09:41:00+00" --target-action=pause restore
```

Without a tool: restore the base backup, set `restore_command` and the target in `postgresql.conf`, create an empty `recovery.signal`, and start the server.

- Always write the time zone in the target.
- The target must be later than the **end** of the chosen base backup.
- Keep `pause` as the action. Connect read-only, inspect the data, and if it is too early, move the target later and restart. After promotion you can only start again from the backup.
- Once satisfied, run `SELECT pg_wal_replay_resume()` to finish recovery and open a new timeline.

### Bring the data back

Export the affected table with `pg_dump -t`, load it into a staging schema in production, and insert the missing rows with a reviewed anti-join. Check triggers, sequences and rows that legitimately changed since.

## Pitfalls

- **"recovery ended before configured recovery target was reached"** (fatal since version 13) means WAL is missing or the target lies beyond the last commit. Look for a gap in the archive before you change the target.
- **Settings lower than the primary's** for `max_connections`, `max_worker_processes`, `max_wal_senders`, `max_prepared_transactions` or `max_locks_per_transaction` pause or abort hot-standby recovery on a small restore host. Copy them.
- **The restored instance archives into the same repository** and can mix timelines. Set `archive_mode = off` until it has its own destination.
- **It also starts your cron extensions, subscriptions and outbound jobs.** Isolate its network first.
- **`archive_command` must fail when the destination file exists with different content**, and must return non-zero on error. A plain `cp` that overwrites loses the chain silently.
- **`archive_timeout` is 0 by default**, so a quiet database can have hours of changes in a segment not yet shipped.

## Verify

- `SELECT pg_last_xact_replay_timestamp()` on the paused instance is just before the mistake.
- Row counts and a business total match an independent source, such as yesterday's report.
- After the repair, the anti-join between the recovered and production tables returns only rows you chose to omit.
- Record the elapsed time from detection to usable data, and compare it with the stated recovery objective.

## References

- [Continuous archiving and PITR](https://www.postgresql.org/docs/current/continuous-archiving.html)
- [Recovery target settings](https://www.postgresql.org/docs/current/runtime-config-wal.html#RUNTIME-CONFIG-WAL-RECOVERY-TARGET)
- [pgBackRest user guide](https://pgbackrest.org/user-guide.html)
