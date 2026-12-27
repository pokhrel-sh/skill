---
name: build-async-io-with-io-uring
description: Build Linux storage or network I/O on io_uring with liburing, covering setup flags, buffer lifetime, multishot requests, back-pressure and fallback when it is disabled. Use when epoll syscall overhead or blocking file reads limit throughput, or when io_uring_setup returns EPERM or ENOSYS, CQEs vanish, or iou-wrk threads multiply. Not for portable readiness loops; see build-event-loops-with-epoll-and-kqueue.
license: MIT
metadata:
  subcategory: io
  technologies: linux, liburing, c
  stage: implement
  level: staff
  environment: linux
  tools: liburing, perf, bpftrace
  outputs: ring event loop, feature probe with fallback, benchmark
  related: build-event-loops-with-epoll-and-kqueue, apply-zero-copy-transfer, diagnose-disk-io-bottlenecks, configure-seccomp-and-landlock, tune-linux-kernel-parameters
  version: '1.0'
  provenance: original
---

# Build async I/O with io_uring

End state: one ring per thread, every buffer owned until its completion arrives, multishot requests re-armed, overflow impossible or handled, and a working fallback where the kernel or sandbox refuses io_uring.

## Discover

- `uname -r` on **production**, not your laptop. Useful floors: 5.19 (multishot accept, provided buffer rings), 6.0 (multishot receive, `SEND_ZC`, `SINGLE_ISSUER`), 6.1 (`DEFER_TASKRUN`).
- Whether it is allowed. `io_uring_setup` returning `EPERM` has two usual causes: `sysctl kernel.io_uring_disabled` is 1 or 2 (added in 6.6), or a seccomp profile. Docker's default profile dropped io_uring in Engine 25.
- Whether it will help. Buffered reads that hit the page cache gain little over `pread`. The wins are `O_DIRECT` at high queue depth and many small socket operations batched per system call.

## Workflow

1. Create the ring per thread, with a fallback for older kernels:

   ```c
   struct io_uring_params p = {0};
   p.flags = IORING_SETUP_SINGLE_ISSUER | IORING_SETUP_DEFER_TASKRUN |
             IORING_SETUP_CQSIZE;
   p.cq_entries = 4096;
   int r = io_uring_queue_init_params(256, &ring, &p);
   if (r == -EINVAL) {            /* flag unknown to this kernel */
     memset(&p, 0, sizeof p);
     r = io_uring_queue_init_params(256, &ring, &p);
   }
   ```

   With `SINGLE_ISSUER` the submitting task must be the one that created the ring; another thread gets `-EEXIST`. Create it inside the worker, not in `main`.

2. Probe opcodes with `io_uring_get_probe_ring` and `io_uring_opcode_supported` instead of comparing kernel versions; distributions backport.
3. Loop on `io_uring_submit_and_wait_timeout`, then drain with `io_uring_for_each_cqe` and one `io_uring_cq_advance`. Under `DEFER_TASKRUN` completions are only processed when you enter the kernel to wait, so a loop that merely peeks sees nothing.
4. Put a pointer or index to a per-request struct in `user_data`. That struct owns the buffer, the `iovec` and any `sockaddr` until the **final** CQE, even if the connection has closed.
5. For receives, register a provided buffer ring and use multishot receive. Whenever a CQE lacks `IORING_CQE_F_MORE`, the request has ended and must be re-armed. `-ENOBUFS` means the buffer ring ran dry: return buffers, then re-arm.
6. For shutdown, cancel with `io_uring_prep_cancel`, and wait for both the cancel's CQE and the target's CQE before freeing.

## Decisions

| Feature | Turn it on when |
|---|---|
| `IORING_SETUP_SQPOLL` | A core can be dedicated and load is steady. Otherwise it burns CPU, and sleeps after `sq_thread_idle` anyway |
| Registered files and buffers | The same descriptors or buffers are reused at high rate. Counts against `RLIMIT_MEMLOCK` |
| `SEND_ZC` | Payloads are large. It posts two CQEs; the one with `IORING_CQE_F_NOTIF` frees the buffer |
| Linked SQEs | Steps have a strict order. A short read counts as failure and cancels the rest of the chain |

## Pitfalls

- A result can be short, just like `read`. Resubmit the remainder.
- Errors arrive as negative values in `cqe->res`; `errno` is not set.
- Operations that cannot run without blocking go to `iou-wrk` kernel threads. Bounded workers default to at most four per CPU, but unbounded ones are limited only by `RLIMIT_NPROC`. Cap them with `io_uring_register_iowq_max_workers`.
- More requests in flight than CQ entries causes overflow; the kernel buffers the excess, and `io_uring_enter` can return `EBUSY` until you reap. Size the CQ for multishot traffic, which produces many CQEs from one SQE.
- seccomp sees `io_uring_enter`, not the individual operations. For sandboxed code use `io_uring_register_restrictions`, and note that `strace` shows none of the I/O.
- Do not use a ring across `fork`.

## Verify

- Run the test suite with the ring size reduced to 2, which forces full SQ, overflow and partial-batch paths.
- Kill peers mid-transfer under ASan; completions after close are where use-after-free hides.
- Run once with `kernel.io_uring_disabled=2` to exercise the fallback.
- Benchmark against the existing path at queue depths 1, 32 and 256, and report CPU per operation. At depth 1 expect no gain.

## References

- [io_uring_setup(2)](https://man7.org/linux/man-pages/man2/io_uring_setup.2.html)
- [io_uring(7)](https://man7.org/linux/man-pages/man7/io_uring.7.html)
- [liburing: io_uring and networking in 2023](https://github.com/axboe/liburing/wiki/io_uring-and-networking-in-2023)
- [kernel.io_uring_disabled](https://docs.kernel.org/admin-guide/sysctl/kernel.html#io-uring-disabled)
