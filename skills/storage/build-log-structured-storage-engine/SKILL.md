---
name: build-log-structured-storage-engine
description: Implement an LSM-tree key-value engine with a write-ahead log, memtable, sorted runs, compaction and correct deletes. Use when building or debugging a write-heavy embedded store, when deleted keys come back, writes stall during compaction, read latency climbs with file count, or recovery loses or invents data after a crash. Not for read-mostly page stores; see implement-b-tree-storage.
license: MIT
metadata:
  subcategory: systems
  technologies: lsm-tree, rocksdb, c++, rust, go
  stage: implement
  level: staff
  environment: linux
  tools: db_bench, fio
  outputs: storage engine components, amplification measurements, crash test suite
  related: implement-b-tree-storage, implement-write-ahead-logging, write-crash-consistent-files, use-atomics-and-memory-ordering, design-binary-serialization-formats
  version: '1.0'
  provenance: original
---

# Build a log-structured storage engine

End state: acknowledged writes survive power loss, a scan sees one consistent snapshot, deletes stay deleted, and write, read and space amplification are measured numbers.

## Workflow

1. **Give every write a sequence number** and store entries as (key, sequence descending, type). Snapshots, atomic batches and recovery all depend on it, and adding it later rewrites the file format.
2. **Write path**: append the batch to the log, `fdatasync` according to the durability setting, apply to the memtable, then publish the sequence number to readers. Group commit lets one sync serve all waiting writers and is usually the largest throughput gain.
3. **Flush** a full memtable, made immutable, to a sorted table: data blocks with restart points, a filter, an index and a footer. Checksum each block. The order is: sync the file, sync its directory, record it in the manifest, sync the manifest, and only then delete the old log.
4. **Treat the manifest as the truth.** It is an append-only log of files added and removed. On open, files it does not mention are leftovers from a crash and can be removed.
5. **Read path**: memtable, immutable memtables, level 0 from newest to oldest, then one file per deeper level. A Bloom filter at 10 bits per key gives about a 1% false positive rate and spares most useless block reads. It does not help range scans.
6. **Choose compaction.**

   | Policy | Write amplification | Space amplification | Fits |
   |---|---|---|---|
   | Leveled, factor 10 | High, around 10 per level | Low, about 1.1 | Reads and tight space |
   | Tiered | Low | Can approach the number of runs per tier, plus temporary doubling | Ingest-heavy |
   | FIFO by time | Minimal | None | Expiring time series |

7. **Apply back-pressure gradually.** Slow writers a little as level 0 grows, before stopping them at a hard limit. Without the slowdown, latency alternates between fine and frozen.

## Pitfalls

- **Dropping a tombstone too early resurrects data.** Remove it only when no older version can exist in any deeper level *and* no snapshot needs it. Checking only the files in the current compaction is the classic mistake.
- **A torn log tail is normal; a damaged middle is not.** Stop at the first bad record, but if valid records follow it, report corruption instead of silently dropping committed data.
- **Returning from a failed `fsync` and retrying.** On Linux the dirty pages may already be marked clean, so the second call succeeds without the data. Treat the failure as fatal and recover from the log.
- **Open iterators pin files.** One forgotten iterator prevents deletion of compacted inputs and fills the disk. Track the oldest one and expose its age.
- **Range deletes written as millions of tombstones** make the next scan crawl through them. Add a range tombstone type, or trigger compaction by tombstone density.
- **Benchmarks shorter than the first deep compaction** show memtable speed only. Load several times more than memory and run until the levels are stable.

## Verify

- Compare against an in-memory ordered map with random operations, snapshots, reopening and forced compactions in between.
- Simulate power loss by dropping unsynced writes at every sync point, using a fault-injecting file layer. After reopening, state equals a prefix of acknowledged batches.
- Report bytes written to the device divided by bytes from the user, tables touched per point read, and disk size over live data, all in steady state.
- Flip bits in data, index, filter and manifest blocks. Every read returns an error, never a wrong value.

## References

- [RocksDB leveled compaction](https://github.com/facebook/rocksdb/wiki/Leveled-Compaction)
- [RocksDB write stalls](https://github.com/facebook/rocksdb/wiki/Write-Stalls)
- [LevelDB implementation notes](https://github.com/google/leveldb/blob/main/doc/impl.md)
- [The LSM-tree paper (O'Neil et al.)](https://www.cs.umb.edu/~poneil/lsmtree.pdf)
