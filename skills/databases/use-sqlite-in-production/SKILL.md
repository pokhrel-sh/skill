---
name: use-sqlite-in-production
description: Configure SQLite for a production server or embedded application with WAL, correct write transactions, safe backups and strict typing. Use when "database is locked" or SQLITE_BUSY appears under concurrency, when the -wal file keeps growing, when a copied database file is corrupt or missing data, or when deciding whether SQLite can back a web service.
license: MIT
metadata:
  subcategory: relational
  technologies: sqlite
  stage: operate
  level: mid
  environment: any
  tools: sqlite3
  outputs: connection settings, write path, backup job, restore test
  related: choose-database-engine, choose-transaction-isolation-levels, verify-backups-by-restoring, resolve-lock-contention
  version: '1.0'
  provenance: original
---

# Use SQLite in production

End state: every connection opens with the same pragmas, writes queue instead of failing, and a backup taken under load restores cleanly.

## Decisions

It fits when one host writes, total write time fits in a single queue, and short downtime on host loss is acceptable or covered by streaming the WAL elsewhere. Choose a server database when several machines must write, or when the only storage is a network filesystem: WAL mode depends on shared memory and does not work there.

## Workflow

1. **Set pragmas on every connection.** Only `journal_mode` persists in the file; the others reset each time.

   ```sql
   PRAGMA journal_mode = WAL;
   PRAGMA busy_timeout = 5000;
   PRAGMA synchronous = NORMAL;
   PRAGMA foreign_keys = ON;
   ```

   Foreign keys are off by default, and declared constraints are ignored until you enable them. `NORMAL` in WAL mode cannot corrupt the database, but a power cut can lose the latest commits. Use `FULL` for payments.
2. **Start write transactions with `BEGIN IMMEDIATE`.** This is the fix for "locked despite a timeout". A plain `BEGIN` that reads and then writes must upgrade its snapshot; if another connection committed in between, SQLite returns `SQLITE_BUSY_SNAPSHOT` **at once, ignoring `busy_timeout`**. Waiting could not help, because the snapshot is already stale.
3. **Use one writer connection** and a pool of read-only ones. Queueing in the application is fairer than lock polling.
4. **Keep transactions short.** Batch inserts, since each commit is a sync, but never hold a write transaction across a network call.
5. **Declare tables `STRICT`** (3.37+). Otherwise a string goes into an INTEGER column without an error.
6. **Run `PRAGMA optimize`** periodically and when closing long-lived connections, so the planner has statistics.
7. **Back up with the engine**, not `cp`:

   ```bash
   sqlite3 app.db "VACUUM INTO 'backup.db'"
   sqlite3 backup.db "PRAGMA integrity_check"
   ```

   The target file must not already exist. For near-continuous recovery, stream the WAL to object storage with Litestream.

## Pitfalls

- **Copying `app.db` without `app.db-wal`** loses recent commits, and copying during a write can corrupt the copy.
- **The WAL grows without bound** when readers always overlap, because a checkpoint cannot reset it. Close idle cursors: an unfinalised `SELECT` is a read transaction. Truncate during a quiet moment with `PRAGMA wal_checkpoint(TRUNCATE)`, and check the first returned column, where 1 means it was blocked.
- **A WAL-reset race can corrupt data** in versions 3.7.0 through 3.51.2 when two connections write or checkpoint at the same instant. It is rare. Upgrade to 3.51.3 or later, or a patched 3.44.6 or 3.50.7, and check the *linked* library with `SELECT sqlite_version()`, because language runtimes bundle their own.
- **Containers discard the file.** Mount a volume, and avoid rolling deploys that start a second writer on another node.
- **`ALTER TABLE` is limited.** Changing a constraint means creating a new table, copying and renaming, with foreign keys disabled *outside* the transaction, because the pragma does nothing inside one.
- **Transactions across `ATTACH`ed files are not atomic as a set** in WAL mode after a crash.
- **Language drivers alter transaction handling.** Python's `sqlite3` in its legacy mode opens deferred transactions implicitly. Set `isolation_level=None` and issue `BEGIN IMMEDIATE` yourself.

## Verify

- Run 20 concurrent writers and 50 readers for ten minutes. There are zero busy errors, and p99 write latency is acceptable.
- Kill the process with SIGKILL during writes, reopen, and run `PRAGMA integrity_check` and `PRAGMA foreign_key_check`.
- Restore last night's backup on another machine and start the application against it.
- Alert on the size of the `-wal` file.

## References

- [Write-ahead logging](https://www.sqlite.org/wal.html)
- [Result codes: SQLITE_BUSY_SNAPSHOT](https://www.sqlite.org/rescode.html#busy_snapshot)
- [How to corrupt an SQLite database file](https://www.sqlite.org/howtocorrupt.html)
- [Appropriate uses for SQLite](https://www.sqlite.org/whentouse.html)
