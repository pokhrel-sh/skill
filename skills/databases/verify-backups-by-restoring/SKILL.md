---
name: verify-backups-by-restoring
description: Automate restore tests that prove database backups are complete, uncorrupted and fast enough to meet recovery objectives. Use when backups run but nobody has restored one, when an audit asks for restore evidence, when a restored database gives wrong query results after an OS change, or when setting up backups for PostgreSQL, MySQL or a managed service. Not for rewinding after a mistake; see recover-postgresql-point-in-time.
license: MIT
metadata:
  subcategory: operations
  technologies: postgresql, mysql, pgbackrest, xtrabackup
  stage: test
  level: mid
  environment: linux
  tools: pg_verifybackup, pg_amcheck, pgbackrest, xtrabackup
  outputs: scheduled restore job, check suite, measured recovery time, evidence log
  related: recover-postgresql-point-in-time, design-cloud-backup-strategy, design-ransomware-resistant-backups, exercise-disaster-recovery, build-incremental-backups-with-restic-or-borg
  version: '1.0'
  provenance: original
---

# Verify backups by restoring them

End state: a scheduled job restores the latest backup into isolation, checks its contents, records how long it took, and alerts when any of this does not happen.

## Workflow

1. **Restore from where disaster would leave you**: the off-site copy, using credentials and keys kept outside the production account, onto a newly created host. A test that uses the backup server's local cache proves little.
2. **Isolate the target first.** Block outbound traffic. A restored database can bring back scheduled jobs, webhooks, foreign data wrappers and subscriptions that act on production.
3. **Run the checks in order**, cheapest first:

   | Level | PostgreSQL | MySQL |
   |---|---|---|
   | Files intact | `pg_verifybackup` against the manifest, or `pgbackrest verify` | `xtrabackup --prepare` ends with "completed OK!" |
   | Server starts and recovers | Reaches consistency, no missing WAL | Starts without InnoDB errors |
   | Structure sound | `pg_amcheck --all --heapallindexed` | `mysqlcheck --all-databases` |
   | Content plausible | Queries below | Queries below |
   | Application works | Read-only smoke tests | Same |

4. **Check content against production**, not merely for non-emptiness: row counts of key tables within a tolerance, a business total for a closed period, and the age of the newest row.

   ```sql
   SELECT count(*) AS n, max(created_at) AS newest,
          now() - max(created_at) AS data_age
   FROM orders;
   ```

   `data_age` is your actual recovery point.
5. **Time each phase**: provision, download, restore, replay, index build, checks. The total, not the restore command alone, is the figure to compare with the objective.
6. **Record evidence** (backup ID, duration, results) and destroy the instance, which holds real personal data.

## Decisions

- **How often?** Weekly in full for the main databases, after every major version or tooling change, and with a rotating sample when there are many.
- **Logical or physical?** Logical dumps move between versions and platforms but rebuild all indexes, which can take many hours at terabyte scale. Physical backups restore at disk speed and permit point-in-time recovery. Large systems need physical backups, plus occasional dumps as protection against corruption at file level.

## Pitfalls

- **`pg_dump` omits roles and tablespaces.** Save `pg_dumpall --globals-only` as well, or the restore fails on ownership and grants.
- **Collation differences corrupt text indexes silently.** Restoring a physical backup on an OS with another glibc version changes sort order, so lookups miss rows that exist. Watch for "collation version mismatch", and `REINDEX` affected indexes.
- **`mysqldump` without `--single-transaction`** either locks tables or gives an inconsistent copy, and DDL during the dump breaks it even with the flag.
- **A pipeline hides failures.** `pg_dump | gzip > file` returns gzip's status. Set `pipefail`, and alert on unexpected size changes.
- **Cloud snapshots load lazily.** An instance restored from a snapshot is "available" within minutes, but first reads fetch blocks from object storage, so full speed may be hours away.
- **`psql` continues after errors** when loading a plain dump. Use `-v ON_ERROR_STOP=1`.
- **Missing extensions or keys** on the new host are the usual first-time failure. Encrypted backups are worthless if the key was stored on the lost server.

## Verify

- Damage a copy of a backup deliberately, and confirm that the job fails and somebody is notified.
- Pause the schedule and confirm that the "no successful restore in N days" alert fires.
- Have an engineer who did not write the procedure follow it on their own.

## References

- [pg_verifybackup](https://www.postgresql.org/docs/current/app-pgverifybackup.html)
- [pg_amcheck](https://www.postgresql.org/docs/current/app-pgamcheck.html)
- [Percona XtraBackup: prepare a backup](https://docs.percona.com/percona-xtrabackup/8.4/prepare-full-backup.html)
