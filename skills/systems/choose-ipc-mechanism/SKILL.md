---
name: choose-ipc-mechanism
description: Choose between pipes, Unix domain sockets, shared memory, loopback TCP, message queues and gRPC for processes on one host, using message size, trust, lifetime and platform. Use when splitting a program into processes, adding a sidecar or plugin host, arguing that shared memory is faster, or fixing partial messages and stale socket files. Not for cross-host messaging.
license: MIT
metadata:
  subcategory: processes
  technologies: posix, linux, macos, windows
  stage: design
  level: senior
  environment: any
  tools: strace, perf
  outputs: mechanism decision, framing and security rules
  related: build-shared-memory-ring-buffers, spawn-and-supervise-child-processes, design-binary-wire-protocols, apply-zero-copy-transfer, design-security-boundaries-and-sandboxing
  version: '1.0'
  provenance: original
---

# Choose an IPC mechanism

End state: a mechanism picked from measured message size and rate, with framing, authentication, peer-death behaviour and version negotiation decided before the first message format.

## Decisions

Start with a **Unix domain socket** and leave it only for a reason in this table.

| Need | Choose |
|---|---|
| Parent and child, one-way stream | Pipe |
| Request/response, several clients, or passing descriptors | Unix stream socket |
| Message boundaries kept, on Linux | Unix `SOCK_SEQPACKET`. macOS does not support it for `AF_UNIX`, so frame a stream there |
| Payloads of hundreds of KiB or more at high rate (frames, tensors) | Shared memory for payload, socket for control |
| Under ~5 µs latency and a dedicated core on each side | Shared-memory ring with spinning |
| Windows native | Named pipe; `AF_UNIX` stream sockets also exist from Windows 10 1803, without descriptor passing |
| Must also work across hosts later | TCP or gRPC, bound to loopback or to a Unix socket |
| Desktop or system service on Linux | D-Bus for control, never for bulk data |

Shared memory removes copies but not wake-ups. For small messages the scheduler round trip dominates, and a socket is about as fast and far simpler.

The hybrid is the usual answer for media: create a `memfd`, pass it once with `SCM_RIGHTS`, and send small "frame 7 is ready in slot 3" messages over the socket.

## Workflow

1. Write down size distribution, rate, direction, number of peers, trust between them, and who restarts whom.
2. Prototype the socket version and measure round-trip and throughput at real sizes. Move on only if it misses the target.
3. Define framing: 4-byte length, then type, then payload, with a maximum length checked before allocating. Stream sockets split and merge writes at will.
4. Exchange a protocol version in the first message, since the two processes will be upgraded at different times.
5. Authenticate. Prefer `socketpair` inherited by the child, which has no name to attack. For a named socket, place it in a 0700 directory and check `SO_PEERCRED` (Linux) or `getpeereid` (macOS, BSD).
6. Define what each side does when the other dies: end-of-file on a socket or pipe is the notification. Shared memory gives none, which is another reason to keep a socket next to it.

## Pitfalls

- `sun_path` holds 108 bytes on Linux and 104 on macOS. Test directories and app containers exceed it easily; the error is `ENAMETOOLONG` or a silently truncated path.
- A leftover socket file gives `EADDRINUSE`. Do not unlink blindly: try to connect first (or hold a lock file), or you cut off a running instance.
- Linux abstract sockets have no file permissions, and any process in the network namespace can connect. Check credentials.
- Pipe writes are atomic only up to `PIPE_BUF`: 4096 on Linux, 512 on macOS. Longer writes from several processes interleave.
- Loopback TCP is reachable by every local user and by browsers through DNS rebinding. Require a token and check `Host`.
- Both sides writing large messages before reading fill both buffers and deadlock. Read while writing, or limit outstanding requests.
- Received descriptors must be closed even on malformed messages. Truncated ancillary data (`MSG_CTRUNC`) means some were lost.
- POSIX message queues default to 10 messages of 8 KiB on Linux, and do not exist on macOS.

## Verify

- Send messages of 1 byte, exactly the buffer size, and the maximum, with the receiver reading one byte at a time.
- Kill either side with `SIGKILL` mid-message. The survivor notices within the documented time and reconnects cleanly.
- Connect as another user and confirm rejection.
- Compare p50 and p99 round trip against the target on a loaded machine, not an idle one.

## References

- [unix(7)](https://man7.org/linux/man-pages/man7/unix.7.html)
- [pipe(7)](https://man7.org/linux/man-pages/man7/pipe.7.html)
- [Windows named pipes](https://learn.microsoft.com/en-us/windows/win32/ipc/named-pipes)
