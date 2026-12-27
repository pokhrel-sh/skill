---
name: implement-write-ahead-logging
description: Design a write-ahead log for an embedded store or stateful service, covering record framing, torn-tail detection, group commit, segment recycling, checkpoints and idempotent replay. Use when building durable state without a database, recovery replays garbage or stops early, commits are limited by fsync rate, or the log grows forever. Not for whole-file replacement; see write-crash-consistent-files.
license: MIT
metadata:
  subcategory: io
  technologies: posix, linux, c++, rust, go
  stage: design
  level: staff
  environment: any
  tools: dm-log-writes, strace, fio
  outputs: log format, recovery procedure, crash test harness
  related: write-crash-consistent-files, build-log-structured-storage-engine, implement-journaling-and-recovery, implement-b-tree-storage, detect-and-repair-bit-rot
  version: '1.0'
  provenance: original
---

# Implement write-ahead logging

End state: an acknowledged operation survives power loss, an unacknowledged one is either fully applied or absent, recovery time is bounded by checkpoints, and damage in the middle of the log is reported rather than silently skipped.

## Record format

```text
| length u32 | crc32c u32 | lsn u64 | type u8 | payload ... |
crc covers: length, lsn, type, payload
```

- Include the **length** in the checksum, or a torn length field sends the reader to a random offset.
- Include the **LSN**, and check that it is exactly the expected next one. In recycled or preallocated segments an old record has a valid checksum; only the sequence number shows that it is stale.
- Reject length 0. A zero-filled tail otherwise parses as endless empty records, since some CRC variants give 0 for zero input.
- Cap the length before allocating.

## Workflow

1. **Append, sync, acknowledge, then apply** to the main structure. Modified pages must not reach disk before the log record that describes them (page LSN ≤ flushed LSN).
2. **Group commit.** One leader writes everything queued and syncs once; followers wait for the flushed LSN to pass theirs. The batch forms naturally while the previous sync runs, so add an artificial delay only if a benchmark supports it.
3. **Preallocate segments** and fill them with zeros. `posix_fallocate` alone leaves unwritten extents on ext4 and XFS, whose first write needs a metadata commit at each sync, so `fdatasync` stays slow. Sync the directory after creating a segment.
4. **Sync with `fdatasync`** or open with `O_DSYNC`; on macOS use `F_FULLFSYNC`. Benchmark on the real disk with `fio --fdatasync=1 --bs=4k --rw=write`. A result far above what the device can do means that a cache is lying to you.
5. **Checkpoint**: flush the state up to LSN *N*, make it durable, atomically record *N*, and only then delete or recycle segments below it. Bound both log size and replay time.
6. **Recover**: read the checkpoint, scan forward, stop at the first invalid record, and replay idempotently. Skip a page or key whose stored LSN is already at or beyond the record's.
7. **Truncate the invalid tail** and sync before accepting new appends. Otherwise a new shorter record can be followed by leftover bytes that parse as valid.

## Torn tail or corruption?

An invalid record is a normal torn tail only if nothing valid follows it. If a later segment, or a later record with a higher LSN, checks out, then acknowledged data was damaged. Stop and require an operator decision or a replica, instead of truncating committed work.

## Pitfalls

- **A failed sync is fatal.** The kernel may discard the dirty pages and report success on the next call. Crash and recover from the log; PostgreSQL panics for this reason.
- Sharing a disk with a noisy writer makes commit latency follow *its* journal commits.
- Logical records ("increment x") are not idempotent. Log the result, or guard with the LSN.
- Data pages larger than the device's atomic write unit can tear too. Log a full page image at the first change after a checkpoint, or use copy-on-write pages.
- One stuck reader or replication slot that pins old segments fills the disk. Set a limit and an alert.
- Replaying external side effects such as e-mails on recovery sends them twice. Log an intent and a completion.

## Verify

- Truncate a sample log at **every byte offset** and flip a bit at every offset. Recovery must yield a prefix of the operations or an explicit corruption error, never other data.
- Run a workload that prints each acknowledgement to another machine, cut the VM's power, recover, and compare. Repeat hundreds of times. Killing the process alone does not exercise the disk path.
- Crash during recovery and recover again; the result must be the same.
- Alert on sync p99, log bytes since the last checkpoint, and estimated replay time.

## References

- [PostgreSQL: reliability and the write-ahead log](https://www.postgresql.org/docs/current/wal-reliability.html)
- [SQLite WAL file format](https://www.sqlite.org/fileformat2.html#walformat)
- [dm-log-writes](https://docs.kernel.org/admin-guide/device-mapper/log-writes.html)
