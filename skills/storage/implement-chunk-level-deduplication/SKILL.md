---
name: implement-chunk-level-deduplication
description: Deduplicate large, changing files by splitting them at content-defined boundaries, sizing the chunk index and packing chunks. Use when backups of similar files or VM images store everything again after a small insert, when a dedup index outgrows memory, or when choosing between fixed blocks, FastCDC and whole-file hashing. Not for exact whole-file copies; see find-duplicate-files-safely.
license: MIT
metadata:
  subcategory: systems
  technologies: fastcdc, buzhash, sha-256
  stage: implement
  level: senior
  environment: any
  tools: none
  outputs: chunker, index sizing, pack format, dedup ratio measurements
  related: build-content-addressable-storage, build-incremental-backups-with-restic-or-borg, choose-lossless-compression, move-large-datasets-between-stores
  version: '1.0'
  provenance: original
---

# Implement chunk-level deduplication

End state: inserting a byte at the start of a large file produces only one or two new chunks, the index fits its memory budget, and restore speed is still acceptable after months of versions.

## Workflow

1. **Measure potential before building.** Chunk a few real versions offline at average sizes of 16, 64, 256 and 1024 KiB, and count unique bytes. If whole-file hashing already gives most of the saving, stop there.
2. **Pick the split method.**

   | Data | Method |
   |---|---|
   | Block devices, VM disks, databases with fixed pages | Fixed-size blocks aligned to the page size: changes happen in place, and this is far cheaper |
   | Documents, archives, logs, source trees | Content-defined chunking with FastCDC or a similar rolling hash |
   | Compressed, encrypted or media files | Whole file only. A small change alters everything after it |

3. **Set minimum, average and maximum sizes**, typically a quarter and eight times the average to begin with. The minimum avoids tiny chunks, and the maximum bounds data without a natural boundary, such as long zero runs.
4. **Use normalised chunking**: a stricter boundary mask before the target size and a looser one after it. Sizes cluster near the average and fewer cuts are forced at the maximum, which is where shift resistance is lost.
5. **Size the index first, since it decides feasibility.** Unique bytes divided by average chunk size gives entries. 1 TiB at 64 KiB is about 16.8 million entries; at roughly 50 bytes each that is 800 MB. At 1 MiB chunks it is 50 MB. Put a Bloom or cuckoo filter in front if the index lives on disk.
6. **Order the pipeline**: chunk, hash, look up, compress, encrypt, pack. Compressing or encrypting first destroys the matches.
7. **Pack chunks into files of 16 to 128 MB** with a local index in each. Individual objects would cost a request per chunk.
8. **Store a recipe per file**: the ordered list of digests and lengths plus a hash of the whole file.

## Pitfalls

- **Changing parameters or the rolling hash table** makes all new chunks differ from the old ones, and storage temporarily doubles. Version them in the repository and treat a change as a migration.
- **Chunk boundaries leak.** With a public chunker and encrypted chunks, the sequence of sizes can identify known files. Use a secret per-repository polynomial or seed when confidentiality matters.
- **Fragmented restores.** The newest version slowly becomes references to packs scattered over years, so the restore you care about is the slowest. Track packs read per GB restored, and rewrite sparse packs.
- **Repacking needs space first.** Reclaiming partly dead packs writes new ones before deleting the old. Keep headroom, and stop before the disk is full.
- **Quoted ratios that include compression or retention.** Thirty nightly copies of unchanged data give 30 to 1 with any method. Report unique bytes added per version.
- **Gzip inputs hide duplication.** Producers can use `gzip --rsyncable` or `zstd --rsyncable`, which resets the stream at content-defined points for a small ratio loss.

## Verify

- Property test: insert, delete and overwrite random ranges in a 1 GB file. Changed chunks are bounded by the edit plus about two neighbours for each.
- Reassemble every file from its recipe and compare the hash of the whole.
- Plot the chunk size distribution on real data. A spike at the maximum means boundaries are not being found.
- Record restore throughput for version 1 and version 100 and keep both in the release checks.

## References

- [FastCDC paper, USENIX ATC 2016](https://www.usenix.org/conference/atc16/technical-sessions/presentation/xia)
- [Borg internals: chunks and index sizes](https://borgbackup.readthedocs.io/en/stable/internals/data-structures.html)
- [restic design: content defined chunking](https://restic.readthedocs.io/en/stable/100_references.html)
