---
name: implement-journaling-and-recovery
description: Add metadata journaling to a filesystem or block store with correct commit ordering, checkpointing, revocation and idempotent replay after a crash. Use when power loss leaves cross-linked blocks, replay resurrects deleted data, the journal fills and deadlocks, or you must prove crash consistency. Not for application file saves; see write-crash-consistent-files, or for database logs; see implement-write-ahead-logging.
license: MIT
metadata:
  subcategory: filesystems
  technologies: c, rust, filesystems, linux
  stage: implement
  level: staff
  environment: linux
  tools: dm-log-writes, fstests, blktrace
  outputs: journal format, commit and replay code, crash test harness
  related: design-on-disk-filesystem-layout, implement-write-ahead-logging, write-crash-consistent-files, implement-fuse-filesystem
  version: '1.0'
  provenance: original
---

# Implement journaling and recovery

End state: after a crash at any instant, mounting replays the log and gives a state equal to some prefix of the committed transactions.

## Workflow

1. **Define the transaction.** Group every metadata block that one operation changes. Reserve log space for the worst case *before* taking locks or modifying anything. Discovering a full log halfway through an operation has no way out.
2. **Write in this order**, waiting at each barrier:
   1. File data, when running in ordered mode.
   2. Descriptor and metadata copies into the log.
   3. Cache flush.
   4. Commit record with a checksum, written with FUA or followed by another flush.
   5. Only now report `fsync` success.
   6. Later, write blocks to their home locations (checkpoint), flush, then advance the log tail.
3. **Pin modified blocks in memory** until their commit is durable. An ordinary writeback that reaches the home location early breaks the whole scheme.
4. **Escape look-alikes.** A journaled block can start with the journal's own magic number. Replace the word in the log copy, set a flag in the descriptor, and restore it on replay.
5. **Record revocations** when a journaled metadata block is freed. If it is later reused as file data, replay would otherwise write the old metadata over the user's file.
6. **Replay in three passes**: scan for the last valid commit, collect revokes, then copy blocks that are not revoked at that sequence or later. Copying whole blocks makes the replay idempotent, so a crash during recovery is harmless.
7. **Keep an orphan list** of files unlinked while open and truncates in progress, and process it after replay.

## Decisions

| Mode | Guarantee | Cost |
|---|---|---|
| Writeback | Metadata consistent; files can show old block contents | Lowest |
| Ordered | No stale contents in newly allocated blocks | One `fsync` can wait for other files' data |
| Data journal | Data and metadata together | Everything is written twice |

- **Commit interval**: ext4 uses 5 seconds. Batching many operations per commit is where the performance comes from; a commit per operation makes throughput equal to the device's flush rate.
- **Checksum in the commit record** lets you send descriptor, blocks and commit together with one flush. It is only sound if replay stops at the *first* bad transaction, never skipping over one.

## Pitfalls

- **Assuming writes complete in order.** Drives reorder within their volatile cache. Completion is not durability without a flush or FUA.
- **A lying stack.** Some USB bridges and VM disk settings (`cache=unsafe`) ignore flushes. Test on such a device and your bugs look like theirs.
- **Advancing the tail before the checkpoint flush** discards the only good copy.
- **Log I/O errors.** After a failed commit, abort the journal and go read-only. Retrying the write can report success for a page the kernel already dropped.
- **Sequence numbers wrap.** Compare by signed difference, and do not accept old transactions left in the circular log: they have valid checksums but the wrong sequence.

## Verify

- Record a workload with the `dm-log-writes` target, then replay to each flush point, mount, and run the checker. This tests every crash state at barrier granularity.
- Between barriers, drop and reorder random subsets of the unflushed writes, and repeat.
- Crash during recovery itself, several times in a row.
- The workload logs each acknowledged `fsync` to a different device. After recovery, every acknowledged item exists.
- Delete a directory, reuse its blocks for a file with known contents, crash, replay, and compare the file.

## References

- [ext4 journal (jbd2) format](https://docs.kernel.org/filesystems/ext4/journal.html)
- [dm-log-writes](https://docs.kernel.org/admin-guide/device-mapper/log-writes.html)
- [Explicit volatile write cache control](https://docs.kernel.org/block/writeback_cache_control.html)
