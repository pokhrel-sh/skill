---
name: choose-synchronization-primitives
description: Pick between mutex, reader-writer lock, condition variable, semaphore, atomic wait, seqlock, RCU and channels for native code, with the platform defaults that bite. Use when designing shared state, replacing a mutex with a shared_mutex for speed, writers starve, timed waits jump with the clock, or a spinlock burns CPU. Not for ordering individual atomics; see use-atomics-and-memory-ordering.
license: MIT
metadata:
  subcategory: concurrency
  technologies: c, c++, pthreads, macos
  stage: design
  level: senior
  environment: any
  tools: perf
  outputs: primitive choice with rationale, locking rules
  related: use-atomics-and-memory-ordering, reduce-lock-contention-in-applications, debug-deadlocks-in-native-code, implement-lock-free-queues, test-concurrent-code-systematically
  version: '1.0'
  provenance: original
---

# Choose synchronization primitives

End state: each shared datum has one named guard, the primitive matches the read/write ratio and hold time you measured, and the choice is written next to the data.

## Decisions

Answer in this order and stop at the first match.

| Condition | Use |
|---|---|
| Data can be per-thread, immutable or handed off | No lock: partition, copy, or a queue |
| Read constantly, replaced rarely as a whole | Swap a pointer to an immutable snapshot (`std::atomic<std::shared_ptr>`, RCU, hazard pointers) |
| Small trivially copyable value, one writer, readers may retry | Seqlock |
| Independent counter or flag | `std::atomic` |
| Critical section under about a microsecond, any ratio | Plain mutex |
| Long read sections, writes rare, many cores | Reader-writer lock |
| Limit on concurrent users of a resource | Counting semaphore |
| Wait for a predicate over several fields | Mutex plus condition variable |
| Wait for one word to change | `std::atomic::wait` (C++20) or a futex |

A reader-writer lock is not a faster mutex. Every reader still writes the shared reader count, so short read sections bounce that cache line and often run slower than a plain mutex. Demand a measurement before accepting one.

## Workflow

1. Write down the invariant and which fields take part. One lock per invariant, not per field.
2. Measure hold time and contention on the simple mutex version first with `perf lock contention` (`-b` for the BPF mode) or `perf trace -s -e futex`.
3. Shorten the critical section (allocate, format and log outside it) before changing the primitive.
4. If contention remains, shard by key hash, then consider the table above.
5. Record the lock order and annotate with Clang's `-Wthread-safety` attributes (`GUARDED_BY`), which turn the comment into a compile error.

## Platform behaviour to know

- glibc `pthread_rwlock_t` prefers **readers** by default, so a steady read load starves writers. `PTHREAD_RWLOCK_PREFER_WRITER_NP` does not change that; only `PTHREAD_RWLOCK_PREFER_WRITER_NONRECURSIVE_NP` does, and it forbids recursive read locking.
- `pthread_cond_timedwait` uses `CLOCK_REALTIME` unless `pthread_condattr_setclock` selects monotonic, so an NTP step stretches or cuts the wait. macOS lacks that attribute; use `pthread_cond_timedwait_relative_np`.
- macOS declares `sem_init` but returns `ENOSYS`. Use named semaphores or `dispatch_semaphore`.
- `os_unfair_lock` on macOS donates priority to the owner. A hand-written spinlock does not, and a low-priority owner on an efficiency core can stall an interactive thread.
- User-space spinlocks fail when the owner is preempted: waiters burn whole time slices. glibc's `PTHREAD_MUTEX_ADAPTIVE_NP` spins briefly and then sleeps.

## Pitfalls

- `if (!ready) cv.wait(lk)` breaks on spurious and stolen wake-ups. Use the predicate form.
- Changing the predicate with an atomic and no lock loses wake-ups, even though the flag itself is safe: the waiter can check, then sleep after your notify. Hold the mutex while modifying it; notifying may happen after unlock.
- `notify_one` with waiters on *different* predicates may wake one that cannot proceed. Use two condition variables, or `notify_all`.
- In a seqlock the payload must be read through relaxed atomics; a plain `memcpy` races and is undefined in C++.
- `std::atomic<std::shared_ptr>` is not lock-free in common standard libraries. Readers contend on an internal lock, so benchmark it at your core count.
- Upgrading from a shared to an exclusive lock deadlocks when two readers try it together. Release, reacquire and re-check.

## Verify

- Benchmark the chosen primitive against the plain mutex at 1, 4 and all cores with the real read/write ratio. Keep the mutex unless the gain matters.
- For reader-writer locks, add a test that holds continuous overlapping reads and asserts that a writer finishes within a bound.
- For timed waits, step the clock in a test container and confirm that the timeout is unaffected.

## References

- [pthread_rwlockattr_setkind_np(3)](https://man7.org/linux/man-pages/man3/pthread_rwlockattr_setkind_np.3.html)
- [Clang thread safety analysis](https://clang.llvm.org/docs/ThreadSafetyAnalysis.html)
- [cppreference: condition_variable](https://en.cppreference.com/w/cpp/thread/condition_variable)
