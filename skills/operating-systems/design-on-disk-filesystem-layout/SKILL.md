---
name: design-on-disk-filesystem-layout
description: Design a versioned on-disk format for a filesystem or block-level store, covering superblocks, allocation, extents, directories, checksums and compatibility flags. Use when creating a filesystem or disk image format, when old tools corrupt newer volumes, when a crafted image crashes the mount code, or when misdirected writes go unnoticed. Not for log replay; see implement-journaling-and-recovery.
license: MIT
metadata:
  subcategory: filesystems
  technologies: c, rust, filesystems
  stage: design
  level: senior
  environment: any
  tools: hexdump, wipefs, fuzzer
  outputs: format specification, mkfs, checker, corrupted image corpus
  related: implement-journaling-and-recovery, implement-fuse-filesystem, design-binary-serialization-formats, use-sparse-and-preallocated-files, fuzz-test-parsers-and-apis
  version: '1.0'
  provenance: original
---

# Design an on-disk filesystem layout

End state: a written specification in which each structure has a size, an endianness, an owner and a checksum, and in which every future change has somewhere to go.

## Workflow

1. **List the invariants before the structures**: each block has one owner or is free, link counts match directory entries, no pointer leaves the device. The checker, the mount code and the tests all derive from that list.
2. **Fix the byte rules.** One endianness, explicit widths, natural alignment, no compiler-dependent packing. Zero reserved fields on write and check them on read, otherwise they can never be given a meaning.
3. **Write the superblock**: magic, UUID, block size, total blocks, feature words, clean/dirty state, checksum. Leave the first 1,024 bytes or more unused so that boot code can live there. Put copies at computable offsets, in different failure regions.
4. **Split features into three words**, as ext4 does:

   | Word | An implementation that does not know a set bit must |
   |---|---|
   | `compat` | Mount normally |
   | `ro_compat` | Mount read-only |
   | `incompat` | Refuse to mount |

   A single version number cannot express "old kernels may read this".
5. **Choose allocation and mapping.** Extents plus per-group bitmaps suit large files. Direct and indirect pointers suit tiny devices. Keep an inode's data near it on rotating disks, and stop caring on NVMe.
6. **Make metadata self-describing**: each block stores its type, its own block number, the filesystem UUID, a generation and a CRC32C. The block number is what catches a write that landed at the wrong address with a valid checksum.
7. **Compute the limits** from field widths and publish them: largest file, volume, name, directory, link count, and the last timestamp. Signed 32-bit seconds end in January 2038.
8. **Write `mkfs`, a dumper and a checker** before the driver. The dumper pays for itself in the first week.

## Decisions

- **In place with a journal, or copy-on-write.** Copy-on-write gives snapshots and atomic updates, at the cost of fragmentation and difficult out-of-space handling. In place is simpler and needs the journal.
- **Block size**: 4 KiB fits the page size and most drives. Never go below the physical sector size (`blockdev --getpbsz`), or each update turns into read-modify-write and may tear.
- **Data checksums** need either copy-on-write or data journaling. With in-place overwrites, data and checksum cannot change together.
- **Directories**: linear lists up to a few blocks, then a hash tree. Use a seeded hash, since a fixed one lets users craft collisions.

## Pitfalls

- **Trusting the image.** USB sticks and VM images are attacker input. Check each count and offset with overflow-safe arithmetic, and detect cycles in directory and extent trees.
- **Reused inode numbers** return a different file through stale NFS handles. Store a generation that changes on each reuse.
- **Old signatures survive.** Reformatting leaves the previous filesystem's magic elsewhere on the device, and `blkid` may report the wrong type. `mkfs` should clear known signature offsets, including the end of the device, where RAID metadata lives.
- **Deleting needs space** in copy-on-write designs. Keep a hidden reserve, or a full volume can never be emptied.
- **One dirty flag** forces a full check after every crash. Record what was in flight instead.

## Verify

- A golden image per format version lives in the repository, and the current code mounts each one.
- Set each unknown bit in each feature word; the mount behaves as in the table.
- Flip every bit of a small image's metadata in turn. Nothing crashes, and each flip is detected or proven harmless.
- Fuzz mount, walk and unmount under AddressSanitizer, starting from the golden images. Recompute checksums in the mutator, or the fuzzer never gets past them.
- Swap two metadata blocks with valid checksums; the self-address check reports both.

## References

- [ext4 disk layout](https://docs.kernel.org/filesystems/ext4/index.html)
- [XFS self-describing metadata](https://docs.kernel.org/filesystems/xfs/xfs-self-describing-metadata.html)
- [EROFS design](https://docs.kernel.org/filesystems/erofs.html)
