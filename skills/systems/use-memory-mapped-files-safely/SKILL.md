---
name: use-memory-mapped-files-safely
description: Decide when mmap beats read or pread, then handle truncation, I/O errors, page size, write-back and cold-page latency correctly. Use when a process dies with SIGBUS on a mapped file, a mapped reader stalls unpredictably, mmap returns EINVAL for an offset, or someone proposes mmap for a database or log reader. Not for inter-process ring buffers; see build-shared-memory-ring-buffers.
license: MIT
metadata:
  subcategory: memory
  technologies: posix, linux, macos, windows
  stage: implement
  level: senior
  environment: any
  tools: strace, perf
  outputs: mapping wrapper, failure tests
  related: use-sparse-and-preallocated-files, write-crash-consistent-files, understand-virtual-memory-and-rss, build-shared-memory-ring-buffers, diagnose-disk-io-bottlenecks
  version: '1.0'
  provenance: original
---

# Use memory-mapped files safely

End state: mapping is used only where it wins, no external truncation or disk error can kill the process unexpectedly, and durable writes do not rely on page write-back.

## Decisions

Map when the file is read-mostly, accessed at random, reused many times, and shared between processes. Prefer `pread` when:

- access is one sequential pass (copying costs less than faulting and tearing down the mapping),
- the file is on a network or removable filesystem, or others may truncate it,
- an event loop thread touches the data, since a page fault blocks the thread and no readiness API can report it,
- you need write ordering. The kernel may write any dirty page at any time, so a write-ahead rule cannot be enforced through a shared mapping.

## Workflow

1. Open, `fstat`, and refuse size 0: `mmap` with length 0 fails with `EINVAL`.
2. Round the offset down to `sysconf(_SC_PAGESIZE)`. A hard-coded 4096 works on x86 and fails on Apple silicon (16 KiB) and some arm64 kernels (64 KiB). On Windows the unit is `dwAllocationGranularity`, 64 KiB, not the page size.
3. Map read-only with `MAP_PRIVATE` or `MAP_SHARED`, then close the descriptor. The mapping holds its own reference.
4. Give the access pattern: `MADV_RANDOM` disables readahead, which matters for index lookups on fast disks; `MADV_SEQUENTIAL` widens it.
5. Pre-fault latency-critical ranges with `MADV_POPULATE_READ` (Linux 5.14). Unlike `MAP_POPULATE` it reports errors.
6. For writes, preallocate with `posix_fallocate`. Storing into a hole on a full disk raises `SIGBUS`, not `ENOSPC`.
7. Persist with `msync(MS_SYNC)` on the range, plus `fsync` if the file size changed. `MS_ASYNC` does nothing useful on modern Linux.

## Surviving SIGBUS

Touching a whole page beyond end-of-file, or one whose read failed, raises `SIGBUS`. Checking the size first does not close the race. In order of preference:

1. **Control the writer**: publish new versions by rename, never by truncating in place. An old mapping then keeps the old inode.
2. Copy into a private buffer with `pread` when the file is untrusted.
3. For a memfd received from another process, require `F_SEAL_SHRINK` through `fcntl(fd, F_GET_SEALS)` before mapping.
4. As a last resort, install a `SIGBUS` handler that checks `si_addr` against registered mappings and `siglongjmp`s out of a tightly scoped access function. Chain to the previous handler for all other addresses.

## Pitfalls

- Bytes between end-of-file and the page end read as zero and accept writes that are never saved. Parsers that rely on a terminating NUL work until the file size is an exact multiple of the page size.
- With `logrotate copytruncate` the file shrinks beneath the mapping; this is the classic source of the crash.
- Other processes can change the bytes between your validation and your use. Copy a header before validating it.
- In Rust, wrapping a mapping as `&[u8]` is unsound if another process can modify the file, which is why `memmap2` marks the constructor `unsafe`.
- Unmapping sends TLB shootdowns to every core running the process. Mapping and unmapping per request scales badly with threads; keep long-lived mappings.
- On Windows a file with an open mapping cannot be truncated or replaced, so update code tested on Linux fails there.

## Verify

- Test: map a two-page file, truncate it to one byte from another process, read page two. The program must return an error rather than die.
- Fill a small tmpfs or loop filesystem and write through the mapping; confirm preallocation reports the lack of space.
- Compare against `pread` with a cold cache (`echo 1 | sudo tee /proc/sys/vm/drop_caches` on a test machine), not only a warm one.
- `perf stat -e major-faults,minor-faults` matches the pattern you intended.

## References

- [mmap(2)](https://man7.org/linux/man-pages/man2/mmap.2.html)
- [madvise(2)](https://man7.org/linux/man-pages/man2/madvise.2.html)
- [Crotty, Leis and Pavlo: Are you sure you want to use MMAP in your DBMS?](https://db.cs.cmu.edu/mmap-cidr2022/)
