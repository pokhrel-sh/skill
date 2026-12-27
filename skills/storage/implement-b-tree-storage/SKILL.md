---
name: implement-b-tree-storage
description: Implement an on-disk B+tree with slotted pages, safe splits, latching and torn-page protection. Use when writing or debugging an index or embedded database, when inserts corrupt a page on split, readers miss keys during concurrent splits, sequential inserts leave pages half empty, or a crash leaves a half-written page. Not for write-heavy ingest; see build-log-structured-storage-engine.
license: MIT
metadata:
  subcategory: systems
  technologies: b+tree, c, rust, go
  stage: implement
  level: staff
  environment: linux
  tools: threadsanitizer, fio
  outputs: page format, insert, delete and scan paths, concurrency protocol, crash tests
  related: build-log-structured-storage-engine, implement-write-ahead-logging, implement-journaling-and-recovery, use-atomics-and-memory-ordering, fuzz-test-parsers-and-apis
  version: '1.0'
  provenance: original
---

# Implement B-tree storage

End state: every committed key is found by lookups and range scans during concurrent splits, pages are reasonably full, and a power cut never leaves an unreadable tree.

## Workflow

1. **Match the page size to the device and workload.** 4 KiB equals the usual atomic write unit; 8 or 16 KiB gives a higher fanout but needs protection against torn writes. Make it a file parameter recorded in the header.
2. **Use a slotted page**: a header (type, LSN, checksum, free pointers, right sibling), a sorted array of slots growing up, and cells growing down from the end. Inserting moves two-byte slots instead of records. Compact the page when free space suffices but is fragmented, before considering a split.
3. **Limit the cell size** so that at least four cells fit in a page, and send longer values to overflow pages. Otherwise a split may fail to make room.
4. **Split at the insertion point when the key goes to the far right.** The middle split leaves ascending inserts at about 50% fill. Detect the append pattern and start a nearly empty right page.
5. **Shorten separators in inner nodes.** A leaf split needs only a key that divides both sides, so store the shortest such prefix. Fanout rises sharply with long string keys.
6. **Keep the root's page number fixed.** On a root split, copy its content to a new child and turn the root into an inner node, so that catalog entries and cached pointers remain valid.
7. **Choose concurrency.** Latch coupling (hold the parent until the child is latched and safe) is simplest. A B-link tree adds a high key and a right-sibling pointer, so that a reader who arrives after a split moves right instead of missing the key; this allows a single latch at a time.
8. **Choose crash safety**: write-ahead logging with full page images after each checkpoint, or copy-on-write with two alternating root pages. The second is far less code and permits one writer at a time.

## Pitfalls

- **Following a child pointer after releasing the parent** without a B-link or version check is the typical cause of missed keys under load. Optimistic readers must re-check the page version *before* using what they read.
- **Reverse scans deadlock** when they latch leaves right to left while splits latch left to right. Try the latch, and restart from the root on failure.
- **Merging at exactly half full** makes a page oscillate between split and merge. Merge at a much lower fill, or only free empty pages.
- **Reusing a freed page at once** lets an older reader or a cached pointer land in unrelated data. Delay reuse until no active transaction can reach it.
- **Writing a data page before its log record** breaks recovery. Compare the page LSN with the flushed LSN each time a page is evicted.
- **Comparing keys by raw bytes** gives wrong orders for signed integers, floats and collated text. Store order-preserving encodings, and record the collation version, as a library upgrade may change sort order.

## Verify

- After each random operation in a debug build, check key order, separator bounds, equal leaf depth, sibling links, and that each page is either reachable or on the free list.
- Compare results with a reference map across thousands of seeds using a tiny page size, such as 256 bytes, which exercises splits constantly.
- Run writers that insert known keys while readers assert that committed keys are present, under ThreadSanitizer.
- Tear writes at 512-byte and 4 KiB boundaries in a simulated device. Recovery restores each page or reports it by checksum.
- Measure average fill for ascending, random and delete-heavy loads.

## References

- [PostgreSQL nbtree README](https://github.com/postgres/postgres/blob/master/src/backend/access/nbtree/README)
- [SQLite database file format](https://www.sqlite.org/fileformat2.html)
- [LMDB API and design notes](https://github.com/LMDB/lmdb/blob/mdb.master/libraries/liblmdb/lmdb.h)
