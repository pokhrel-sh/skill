---
name: use-sparse-and-preallocated-files
description: Create, detect, copy and shrink sparse files, and preallocate space so writes cannot fail midway. Use when a VM image or database file shows a huge size but small usage, a copy or backup inflates it, a memory-mapped write dies with SIGBUS on a full disk, or fallocate returns EOPNOTSUPP.
license: MIT
metadata:
  subcategory: formats
  technologies: linux, macos, windows, ext4, xfs, apfs
  stage: implement
  level: mid
  environment: linux, macos, windows
  tools: fallocate, filefrag, truncate, fsutil
  outputs: allocation strategy, hole-preserving copy commands, enospc tests
  related: use-memory-mapped-files-safely, write-crash-consistent-files, design-on-disk-filesystem-layout, audit-disk-usage-and-reclaim-space, implement-write-ahead-logging
  version: '1.0'
  provenance: original
---

# Use sparse and preallocated files

End state: each large file is deliberately sparse or deliberately reserved, tools that touch it preserve that, and running out of space is reported at a point where you can handle it.

## Decisions

| Goal | Call | Effect |
|---|---|---|
| Large logical size, pay as you write | `ftruncate` | A hole: reads return zeros, later writes can fail with `ENOSPC` |
| Guarantee room before starting | `fallocate(fd, 0, off, len)` | Blocks reserved as unwritten extents, no data written, size grows |
| Reserve ahead of an append-only log | Same with `FALLOC_FL_KEEP_SIZE` | Space reserved while readers see the old length |
| Give back the middle of a file | `FALLOC_FL_PUNCH_HOLE \| FALLOC_FL_KEEP_SIZE` | Both flags are required together |
| Avoid metadata updates while logging | Write zeros once, then overwrite | Later `fdatasync` calls need no extent conversion |

## Workflow

1. **Inspect a file before acting.** `stat -c '%s %b %B' FILE` on Linux gives size and allocated blocks, `filefrag -v FILE` shows extents and flags unwritten ones, and `fsutil sparse queryflag FILE` does it on Windows.
2. **Preallocate with the native call and handle refusal.** glibc's `posix_fallocate` falls back to touching every block when the file system lacks support, which turns an instant call into minutes, and that emulation is unsafe if another process writes at the same time. Call `fallocate` directly, and on `EOPNOTSUPP` decide yourself.
3. **On macOS** use `fcntl(F_PREALLOCATE)` followed by `ftruncate`, as the first reserves without changing the length. `F_PUNCHHOLE` requires offsets aligned to the file system block size.
4. **On Windows** mark the file with `FSCTL_SET_SPARSE` *before* extending it, then release ranges with `FSCTL_SET_ZERO_DATA`. Setting the length of a normal NTFS file reserves the space.
5. **Copy holes on purpose:**

   ```bash
   cp --sparse=always "$SRC" "$DST"
   rsync --sparse "$SRC" "$HOST:$DST"
   tar --sparse -cf out.tar "$SRC"
   ```

   These leave the original untouched. Compare before removing it.
6. **Iterate over data only** with `lseek(SEEK_DATA)` and `lseek(SEEK_HOLE)` in your own backup or checksum tool. A file system may legally report the whole file as data, so treat it as an optimisation.
7. **Shrink an existing file** with `fallocate --dig-holes FILE`, after a backup and with the owner stopped. It changes the file in place.

## Pitfalls

- **Writing through `mmap` into a hole on a full disk raises SIGBUS**, not an error code. Reserve the range before mapping it for writing.
- **Reservation means little on copy-on-write systems.** On Btrfs and ZFS an overwrite goes to new blocks, so preallocating does not guarantee later rewrites. Keep free space instead.
- **Unwritten extents are not free of cost.** The first write to each must record a state change, so `fdatasync` on a preallocated log is slower on the first pass than on reuse.
- **Quota and monitoring disagree** when one counts logical and the other allocated size. Alert on allocated blocks, and separately on total overcommitment of sparse images.
- **Uploading a sparse file** to object storage sends all the zeros. Compress it or store extents with a map.
- **Punched data can survive on the device** and in snapshots. This is not secure erasure.

## Verify

- `du -k` and `du -k --apparent-size` differ for a sparse file and still differ after your copy or restore.
- `cmp` reports no difference between source and copy.
- Fill a small loopback volume and run the writer: failure arrives at reservation time and leaves the existing data readable.
- Trace the application with `strace -e trace=fallocate,ftruncate` to see that the library does what you assumed.

## References

- [fallocate(2)](https://man7.org/linux/man-pages/man2/fallocate.2.html)
- [posix_fallocate(3)](https://man7.org/linux/man-pages/man3/posix_fallocate.3.html)
- [Sparse file operations on Windows](https://learn.microsoft.com/en-us/windows/win32/fileio/sparse-file-operations)
- [lseek(2): SEEK_HOLE and SEEK_DATA](https://man7.org/linux/man-pages/man2/lseek.2.html)
