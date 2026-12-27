---
name: implement-fuse-filesystem
description: Build a user-space filesystem with libfuse 3 or a language binding that behaves correctly under caching, concurrency, unlink-while-open and daemon crashes. Use when a FUSE mount shows stale data, is slow on ls or small writes, hangs, or says "Transport endpoint is not connected". Not for kernel or disk formats; see design-on-disk-filesystem-layout.
license: MIT
metadata:
  subcategory: filesystems
  technologies: fuse, libfuse, linux, c, rust, python
  stage: implement
  level: senior
  environment: linux
  tools: fusermount3, strace, pjdfstest, fsx
  outputs: filesystem daemon, cache policy, posix test results
  related: design-on-disk-filesystem-layout, write-crash-consistent-files, trace-syscalls-with-strace, build-content-addressable-storage
  version: '1.0'
  provenance: original
---

# Implement a FUSE filesystem

End state: a mount that ordinary programs cannot tell from a normal directory within a documented list of exceptions, and that fails with an error rather than a hang.

## Decisions

- **High-level API (paths) or low-level (inodes).** High-level suits read-mostly views and prototypes. Use low-level when files can be renamed while open, for hard links, or when path lookup costs a network trip. Low-level means tracking lookup counts and honouring `forget`; dropping an inode earlier returns wrong files.
- **Cache timeouts are your consistency model.** `entry_timeout` and `attr_timeout` say how long the kernel trusts names and attributes without asking. The high-level library defaults to 1 second. If only your daemon changes data, use minutes and call the `notify_inval_*` functions on change. If others change it, choose the staleness you can accept and write it down.
- **Writeback cache** merges small writes, but then the kernel owns size and mtime. Do not enable it when the backing store changes elsewhere.
- **Bulk data on a local backing file**: kernel 6.9 added passthrough, which skips the daemon for read and write; it currently needs a privileged daemon.

## Workflow

1. **Start with** `getattr`, `readdir`, `open`, `read`, run with `-f -d` (foreground, log each request) and mount it on an empty directory.
2. **Return errors as negative errno**, and choose them deliberately. `ENOENT` for a transient network failure makes programs recreate files; `EIO` makes them stop.
3. **Fill attributes during `readdir`** (`FUSE_FILL_DIR_PLUS`, or `readdirplus`). Otherwise `ls -l` issues one `getattr` per entry, which is why remote directories crawl.
4. **Report write errors in `flush` and `fsync`.** The return value of `release` is discarded, so uploading there loses failures silently. `flush` runs at each `close` of a duplicated descriptor and can occur several times; `release` runs once.
5. **Support the editor sequence**: write a temporary file, `fsync`, `rename` over the original. `rename` has to replace atomically.
6. **Bound every backend call with a timeout**, and handle the interrupt request, or processes stay unkillable in D state.
7. **Set `default_permissions`** unless you check access yourself; without it, mode bits are only decoration.

## Pitfalls

- **Deadlock through yourself.** A daemon that opens a path inside its own mount, even via a library or a log file, blocks waiting for its own reply.
- **`.fuse_hiddenXXXX` files** are the high-level library's emulation of deleting an open file. They persist if the daemon dies.
- **`Transport endpoint is not connected`** means the daemon died, and the mount remains. Clean up with `fusermount3 -u MOUNTPOINT`, and look for the crash that caused it.
- **Other users, including root, get `EACCES`** until you mount with `allow_other`, which needs `user_allow_other` in `/etc/fuse.conf`. Backup agents and containers hit this.
- **Handlers run on several threads.** `-s` hides races in development; shipping without it exposes them.
- **`mmap` fails or is stale with `direct_io`**, which breaks databases and some linkers.

## Verify

- Run `pjdfstest` and review each failure against your list of intended exceptions, then run `fsx` for an hour.
- `git clone`, a build, and `sqlite3` with an integrity check all work on the mount.
- `kill -9` the daemon in the middle of a write: clients get errors at once, remounting works, and no acknowledged data is missing.
- Unlink a file held open and keep reading it.
- Count requests from the `-d` log for `ls -l` on 1,000 files before and after the attribute change.

## References

- [libfuse API documentation](https://libfuse.github.io/doxygen/)
- [FUSE kernel documentation](https://docs.kernel.org/filesystems/fuse/fuse.html)
- [FUSE passthrough](https://docs.kernel.org/filesystems/fuse/fuse-passthrough.html)
