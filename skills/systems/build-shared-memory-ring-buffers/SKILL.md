---
name: build-shared-memory-ring-buffers
description: Build ring buffers between processes in shared memory with safe layout, cross-process wake-ups, crash recovery and protection from a hostile peer. Use when passing frames, audio or telemetry between processes without copies, a shared region raises SIGBUS in Docker, a futex never wakes the other process, or a dead producer leaves the ring stuck. Not for threads in one process; see implement-lock-free-queues.
license: MIT
metadata:
  subcategory: processes
  technologies: linux, macos, c, c++
  stage: implement
  level: staff
  environment: linux
  tools: strace, ipcs, threadsanitizer
  outputs: shared layout header, ring implementation, crash tests
  related: implement-lock-free-queues, choose-ipc-mechanism, use-memory-mapped-files-safely, use-atomics-and-memory-ordering, design-stable-c-abi-libraries
  version: '1.0'
  provenance: original
---

# Build shared-memory ring buffers

End state: two processes built separately agree on the layout, either may crash at any instruction without hanging or corrupting the other, and an untrusted peer cannot cause out-of-bounds access.

## Workflow

1. **Create the region.** On Linux use `memfd_create(name, MFD_CLOEXEC | MFD_ALLOW_SEALING)`, `ftruncate`, then `F_ADD_SEALS` with `F_SEAL_SHRINK | F_SEAL_GROW | F_SEAL_SEAL`, and pass the descriptor over a Unix socket. It has no name to leak or squat. On macOS use `shm_open`, unlink it as soon as the peer is attached, and size it once only: a second `ftruncate` fails.
2. **Reserve the pages.** `ftruncate` on tmpfs promises nothing, and a later store raises `SIGBUS` when the filesystem is full. Call `posix_fallocate`. Docker limits `/dev/shm` to 64 MB by default (`--shm-size`); a memfd is not subject to that mount's limit but is charged to the memory cgroup.
3. **Write a fixed layout header**, shared by both builds:

   ```c
   struct ring_hdr {
     uint32_t magic, version;
     uint32_t capacity, slot_size;      /* capacity is a power of two */
     _Alignas(128) _Atomic uint64_t head;      /* written by producer only */
     _Alignas(128) _Atomic uint64_t tail;      /* written by consumer only */
     _Alignas(128) _Atomic uint32_t wake_seq;  /* futex word */
     _Atomic uint32_t consumer_waiting;
   };
   _Static_assert(offsetof(struct ring_hdr, head) == 128, "layout");
   ```

   Fixed-width types only, and **offsets instead of pointers**, since each process maps at a different address. Check that the atomics are lock-free: a library-lock fallback is per process and protects nothing here.
4. **Initialise, then publish.** Fill every field, then store `magic` with release. The opener loads it with acquire and validates version and size against `fstat`.
5. **Sleep and wake.** Use `futex` *without* `FUTEX_PRIVATE_FLAG`; the private form matches waiters by address space, so the peer never wakes. On macOS 14.4+ use `os_sync_wait_on_address` with `OS_SYNC_WAIT_ON_ADDRESS_SHARED`. An `eventfd` passed with the memfd is simpler when an event loop is involved.
6. **Detect death** through the control socket's end-of-file, or a pidfd. On reconnect create a new region rather than repairing the old one.

## Decisions

- Real-time producer that must never block: overwrite the oldest slot and give each slot a sequence number. The consumer reads the sequence, copies, reads it again, and discards on change.
- Lossless transfer: the consumer's tail gates the producer, and the producer needs a policy for a consumer that stops.
- Variable-size records: insert a "skip" record at the wrap point, or map the buffer twice back to back so that records are contiguous.
- Shared mutex, if you cannot avoid one: `PTHREAD_PROCESS_SHARED` **and** `PTHREAD_MUTEX_ROBUST`. `EOWNERDEAD` tells you to repair the state and call `pthread_mutex_consistent`; forgetting that makes the mutex `ENOTRECOVERABLE` for good.

## Hostile or buggy peers

- Copy an index or length into a local variable **once**, validate the copy, and use only the copy. Re-reading from shared memory allows a change after the check, and compilers may re-read by themselves unless the load is atomic or volatile.
- Take capacity and slot size from your own configuration, not from the header, after the handshake.
- Reject `head - tail > capacity` as corruption.
- Map read-only wherever a side only reads, and give the peer a read-only descriptor.

## Pitfalls

- `std::string`, virtual functions, `std::function` and default `std::mutex` are meaningless in another process.
- ThreadSanitizer does not see synchronisation from another process. Test the algorithm with both ends as threads in one process.
- 32-bit and 64-bit peers disagree on struct padding unless every field is explicitly sized and aligned.

## Verify

- `SIGKILL` each side at random 10,000 times while the other runs. No hang, and no torn record accepted (use a checksum in the test payload).
- Fuzz the header fields from the peer under ASan.
- With the producer idle, the consumer uses about 0% CPU, and `strace` shows one futex wait rather than a timeout loop.

## References

- [memfd_create(2)](https://man7.org/linux/man-pages/man2/memfd_create.2.html)
- [futex(2)](https://man7.org/linux/man-pages/man2/futex.2.html)
- [pthread_mutexattr_setrobust(3)](https://man7.org/linux/man-pages/man3/pthread_mutexattr_setrobust.3.html)
