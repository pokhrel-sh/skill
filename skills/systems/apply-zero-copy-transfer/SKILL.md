---
name: apply-zero-copy-transfer
description: Move bytes between files, sockets and pipes with sendfile, splice, copy_file_range or MSG_ZEROCOPY, and prove that a copy was removed. Use when a file server or proxy burns CPU in copy_user, someone suggests zero copy, sendfile returns EINVAL, or MSG_ZEROCOPY makes things slower. Covers TLS, buffer reuse rules and per-platform limits. Not for general async I/O; see build-async-io-with-io-uring.
license: MIT
metadata:
  subcategory: io
  technologies: linux, macos, c
  stage: optimize
  level: senior
  environment: linux
  tools: perf, strace
  outputs: transfer path, CPU per byte comparison, fallback
  related: build-async-io-with-io-uring, build-event-loops-with-epoll-and-kqueue, use-memory-mapped-files-safely, measure-network-throughput-and-loss, use-sparse-and-preallocated-files
  version: '1.0'
  provenance: original
---

# Apply zero-copy transfer

End state: the profile shows less copying, CPU per gigabyte falls on the real network path, and every zero-copy call has a tested fallback.

## Decisions

| Path | Call | Main condition |
|---|---|---|
| File to socket | `sendfile` | Bytes go out unmodified |
| File to socket with TLS | kernel TLS plus `sendfile` (`SSL_sendfile` in OpenSSL 3) | Kernel and cipher support kTLS. Without NIC offload the kernel still encrypts, so the saving is one copy, not the crypto |
| Socket to socket (proxy) | `splice` through a pipe | At least one side of every `splice` is a pipe |
| File to file | `copy_file_range` | Allows reflinks and server-side copy on NFS |
| Memory to socket | `MSG_ZEROCOPY` (TCP since Linux 4.14), or io_uring `SEND_ZC` | Writes over roughly 10 KB; you can delay buffer reuse |

Zero copy pays for large transfers. For small ones, page pinning and completion handling cost more than the `memcpy`.

## Workflow

1. Confirm that copying is the cost: `perf top -p PID` shows `copy_user_*`, `_copy_to_iter` or `rep_movs` near the top. If time is in TLS, checksums or small-packet handling, stop here.
2. Record a baseline as CPU-seconds per GB at the real request size, not just throughput. A saturated link hides CPU savings.
3. Replace one path, always looping on partial progress:

   ```c
   while (left > 0) {
     ssize_t n = sendfile(sock, file, &off, left);
     if (n > 0) { left -= n; continue; }
     if (n == 0) break;                       /* file was truncated */
     if (errno == EAGAIN) { wait_writable(sock); continue; }
     if (errno == EINTR) continue;
     if (errno == EINVAL || errno == ENOSYS) return copy_loop(sock, file, off, left);
     return -1;
   }
   ```

4. Put headers and body in the same packets: set `MSG_MORE` on the header `send`, or `TCP_CORK` around both calls.
5. For `MSG_ZEROCOPY`: set `SO_ZEROCOPY` on the socket, pass the flag per send, and read completion ranges from the error queue with `recvmsg(MSG_ERRQUEUE)`. Do not touch the buffer until its counter is reported.

## Pitfalls

- **The data is referenced, not snapshotted.** If the file is modified after `sendfile` returns but before the bytes are acknowledged, the peer may receive the new bytes. Serve files that are replaced by rename, never edited in place.
- `sendfile` transfers at most 0x7ffff000 bytes per call, and returns `EINVAL` if the output was opened with `O_APPEND`.
- A cold file makes `sendfile` block on disk even when the socket is non-blocking. Read ahead, or run it on a thread.
- The kernel may copy anyway. A `MSG_ZEROCOPY` completion with `SO_EE_CODE_ZEROCOPY_COPIED` says so, and it always happens on loopback, so a localhost benchmark shows a slowdown.
- `ENOBUFS` from a zero-copy send means that the socket's `optmem` limit or `RLIMIT_MEMLOCK` was reached. Fall back to a normal send for that call.
- `copy_file_range` returned 0 or success on some virtual files (`/proc`, `/sys`) on kernels 5.3 to 5.18. Across filesystems of different types it fails with `EXDEV` since 5.19. Treat 0 at a non-empty source as "use read and write".
- `sendfile` has different arguments and semantics on macOS and FreeBSD: bytes sent come back through a pointer, and may be non-zero **together with** an `EAGAIN` error.
- Compression, templating or a WAF in the path makes the body pass through user space again.

## Verify

- `strace -f -c` shows `sendfile` replacing the read/write pairs, and `perf` shows the copy symbols gone, not merely moved.
- CPU-seconds per GB fell between two **separate hosts**.
- Compare checksums of 0 B, 1 B, 64 KiB±1 and >2 GiB files, with a slow reader that forces partial sends.
- Force `EINVAL` with `strace -e inject=sendfile:error=EINVAL` to run the fallback.

## References

- [sendfile(2)](https://man7.org/linux/man-pages/man2/sendfile.2.html)
- [MSG_ZEROCOPY](https://docs.kernel.org/networking/msg_zerocopy.html)
- [Kernel TLS](https://docs.kernel.org/networking/tls.html)
- [copy_file_range(2)](https://man7.org/linux/man-pages/man2/copy_file_range.2.html)
