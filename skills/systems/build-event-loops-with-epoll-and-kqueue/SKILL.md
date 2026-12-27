---
name: build-event-loops-with-epoll-and-kqueue
description: Write or repair a readiness-based event loop on epoll and kqueue, including edge triggering, stale events, accept handling and cross-thread wake-ups. Use when a connection stalls with data unread, the loop spins at 100% CPU, events arrive for a closed descriptor, accept fails with EMFILE, or an epoll loop is ported to macOS or BSD. Not for completion I/O; see build-async-io-with-io-uring.
license: MIT
metadata:
  subcategory: io
  technologies: linux, macos, bsd, c
  stage: implement
  level: senior
  environment: any
  tools: strace, dtruss
  outputs: event loop, stall and spin tests
  related: build-async-io-with-io-uring, handle-unix-signals-correctly, diagnose-tcp-connection-problems, trace-syscalls-with-strace, spawn-and-supervise-child-processes
  version: '1.0'
  provenance: original
---

# Build event loops with epoll and kqueue

End state: no lost readiness, no spinning, safe close during a batch, bounded work per connection, and the same semantics on Linux and BSD/macOS.

## Decisions

- **Level-triggered** is the default choice. It tolerates partial reads and costs an extra wake-up at worst.
- **Edge-triggered** (`EPOLLET`, `EV_CLEAR`) pays off when you keep write interest registered permanently, or when several threads share one epoll instance. It then *requires* reading and writing until `EAGAIN`.
- **`EPOLLONESHOT`** when worker threads handle events, so two threads never own one connection. Re-arm with `EPOLL_CTL_MOD`; if data came in meanwhile, re-arming reports it.
- Regular files do not work: `epoll_ctl` returns `EPERM` for them, and kqueue reports one readable whenever its offset is short of end-of-file, cached or not. Send file reads to a thread pool.

## Workflow

1. Make every descriptor non-blocking and close-on-exec at creation: `accept4(..., SOCK_NONBLOCK | SOCK_CLOEXEC)`. macOS has no `accept4`; use `fcntl` after `accept`.
2. Store a pointer to the connection object in the event data, not the descriptor number.
3. Process a batch without freeing anything. On close, mark the object dead and put it on a list; free the list **after** the batch. Otherwise a later event in the same batch points at freed memory, or at a new connection that got the same descriptor number.
4. Register for writing only while there is unsent data (level-triggered). A writable socket is almost always ready, so permanent `EPOLLOUT` spins.
5. Cap bytes or iterations per connection per turn. With edge triggering, keep a ready list and return to it, since no new event will come for data left unread.
6. Compute the wait timeout from the nearest timer and recheck with a monotonic clock. `epoll_wait` works in milliseconds, so round up; rounding down spins for the last fraction.
7. Wake the loop from other threads with `eventfd` (Linux), `EVFILT_USER` (kqueue) or a pipe. Coalesce with an atomic flag, so a thousand posts cause one write.

## The stall that people report

Edge-triggered loop, one `read` per event with a 4 KiB buffer, 6 KiB arrive. The remaining 2 KiB sit in the receive queue (`ss -tn` shows non-zero `Recv-Q`), and no edge comes until the peer sends more. If the peer is waiting for your reply, that is never. Loop until `EAGAIN`, or go level-triggered.

## kqueue differences

- One filter per direction: `EVFILT_READ` and `EVFILT_WRITE` are separate events, and `EV_EOF` can arrive **with** unread data still pending. Drain before closing.
- `kevent` submits changes and waits in one call, and errors for individual changes come back as events with `EV_ERROR` set.
- A kqueue descriptor is not inherited by `fork`. An epoll descriptor is, and it keeps referring to the parent's registrations.
- `EVFILT_PROC` with `NOTE_EXIT` and `EVFILT_SIGNAL` replace pidfd and signalfd.

## Pitfalls

- **`EMFILE` on `accept`** leaves the connection queued, so a level-triggered listener fires again at once: 100% CPU. Keep a spare descriptor to close, accept, close, reopen; or stop polling the listener for a short time.
- Closing a descriptor removes it from epoll only when *every* duplicate of the open file description is closed. A `dup` or a forked child keeps delivering events you cannot remove. Call `EPOLL_CTL_DEL` before `close`.
- `EPOLLHUP` and `EPOLLERR` are always reported. Ignoring them because you asked only for `EPOLLIN` causes a spin.
- `EPOLLEXCLUSIVE` (Linux 4.5) reduces thundering herds but may still wake several waiters, cannot be combined with `EPOLLONESHOT`, and cannot be modified later. `SO_REUSEPORT` with one listener per thread distributes load more evenly.
- `EINTR` from `epoll_wait` happens regardless of `SA_RESTART`. Recompute the timeout and continue.

## Verify

- Send one large message and then stay silent, with the server's read buffer set to 1 byte in a test build. A reply must still arrive.
- Leave 1,000 idle connections open: CPU should be near zero and `strace -c -p PID` should show almost no calls.
- Set `ulimit -n 64` and open 100 connections; the loop must stay responsive and recover.
- Close connection B from the handler of A in the same batch, under ASan.

## References

- [epoll(7)](https://man7.org/linux/man-pages/man7/epoll.7.html)
- [epoll_ctl(2)](https://man7.org/linux/man-pages/man2/epoll_ctl.2.html)
- [FreeBSD kqueue(2)](https://man.freebsd.org/cgi/man.cgi?query=kqueue&sektion=2)
