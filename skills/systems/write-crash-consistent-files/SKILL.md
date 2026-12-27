---
name: write-crash-consistent-files
description: Replace or append to files so that a crash or power cut leaves the old or the new content, never a mix or an empty file. Use when config or state files come back zero-length after a reboot, code writes in place, fsync errors are ignored or retried, or save-to-temp-then-rename is missing a step. Not for record logs with replay; see implement-write-ahead-logging.
license: MIT
metadata:
  subcategory: io
  technologies: posix, linux, macos, windows
  stage: implement
  level: senior
  environment: any
  tools: strace, dm-log-writes
  outputs: atomic replace helper, crash test
  related: implement-write-ahead-logging, use-memory-mapped-files-safely, implement-journaling-and-recovery, detect-and-repair-bit-rot, trace-syscalls-with-strace
  version: '1.0'
  provenance: original
---

# Write crash-consistent files

End state: after a crash at any instant, a reader sees one complete version of the file, and once the save function returns success that version is the new one.

## Workflow

To replace a whole file, the order is the whole point. Each step makes the next one safe.

1. Create the temporary file **in the target's directory**, with `O_CREAT|O_EXCL|O_CLOEXEC`. A temp file in `/tmp` makes `rename` fail with `EXDEV`, and the library's fallback is a non-atomic copy.
2. Copy the mode, and owner if you are privileged, from the old file. `mkstemp` creates 0600, so skipping this quietly locks out other readers.
3. Write everything, looping over short writes.
4. `fsync(fd)`. Without it the rename can reach disk before the data: that is the zero-length file.
5. `close(fd)` and check the result. On NFS, `close` is where `ENOSPC` and `EDQUOT` appear.
6. `rename(tmp, target)`.
7. `fsync` a descriptor of the **parent directory**. Until then the rename itself may be lost. That gives the old content, which is consistent but not durable. For a newly created directory, sync its parent too.

```python
def replace_file(path, data):
    folder = os.path.dirname(os.path.abspath(path))
    fd, tmp = tempfile.mkstemp(dir=folder)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            if os.path.exists(path):
                os.fchmod(f.fileno(), stat.S_IMODE(os.stat(path).st_mode))
            os.fsync(f.fileno())
        os.replace(tmp, path)
    except BaseException:
        os.unlink(tmp)
        raise
    dfd = os.open(folder, os.O_RDONLY)
    try:
        os.fsync(dfd)
    finally:
        os.close(dfd)
```

Updating several files as one unit needs a single commit point: write a new directory or generation file, then atomically swap one symlink or manifest that names it.

## Platform differences

- **macOS**: `fsync` pushes data to the drive but does not flush the drive's cache. Use `fcntl(fd, F_FULLFSYNC)` for durability, and fall back to `fsync` where a filesystem rejects it. `F_BARRIERFSYNC` gives ordering only, at lower cost.
- **Linux ext4** detects replace-by-rename and forces the data out (`auto_da_alloc`), which hides a missing step 4 until the code runs on another filesystem or with that mount option off.
- **Windows**: use `FlushFileBuffers`, then `MoveFileExW` with `MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH`, or `ReplaceFileW` to keep ACLs. Both fail while a reader has the file open without `FILE_SHARE_DELETE`, so retry with a limit.

## Pitfalls

- **Never retry a failed `fsync`.** Linux may mark the failed pages clean and report the error once per open descriptor; the second call then succeeds with the data gone. Treat the file as unwritten and write it again from memory to a new file, or stop.
- `fdatasync` is enough for data plus size, but it does not replace the directory sync.
- Replacing by rename breaks hard links, turns a symlink into a regular file (resolve it first), drops extended attributes, and defeats bind-mounted single files in containers, where it fails with `EBUSY`.
- `O_TMPFILE` plus `linkat` cannot overwrite an existing name, so it suits creation, not replacement.
- `sync_file_range` flushes neither metadata nor the device cache. It is a write-smoothing tool, not a durability call.
- A lock file or watcher on the old inode keeps following the old file. Lock a separate, permanent path.

## Verify

- `strace -f -y -e trace=openat,write,fsync,fdatasync,rename,renameat,renameat2,close` shows write, fsync(file), rename, fsync(directory), in that order.
- `kill -9` does **not** test this, since the page cache survives. Use a VM hard reset in a loop, or replay the block log at each flush with `dm-log-writes`, and assert that the file is always one complete version.
- Inject `strace -e inject=fsync:error=EIO` and check that the caller reports failure and the old file is intact.
- Test on a full filesystem: the original must survive and the temp file must be removed.

## References

- [fsync(2)](https://man7.org/linux/man-pages/man2/fsync.2.html)
- [PostgreSQL: data_sync_retry](https://www.postgresql.org/docs/current/runtime-config-error-handling.html)
- [ext4 mount options (auto_da_alloc)](https://docs.kernel.org/admin-guide/ext4.html)
- [dm-log-writes](https://docs.kernel.org/admin-guide/device-mapper/log-writes.html)
