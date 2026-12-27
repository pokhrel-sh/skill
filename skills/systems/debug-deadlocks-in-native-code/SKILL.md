---
name: debug-deadlocks-in-native-code
description: Diagnose a hung C, C++ or Rust process by capturing stacks, naming lock owners and drawing the wait cycle, then prevent recurrence with lock ordering. Use when a process is stuck at 0% CPU, threads sit in futex_wait, __lll_lock_wait or pthread_cond_wait, a service hangs at shutdown, or a child freezes after fork. Not for asyncio or JVM hangs.
license: MIT
metadata:
  subcategory: concurrency
  technologies: c, c++, rust, pthreads
  stage: debug
  level: senior
  environment: linux
  tools: gdb, lldb, threadsanitizer
  outputs: wait-for graph, root cause, lock-order rule
  related: debug-with-gdb-and-lldb, choose-synchronization-primitives, debug-data-races, handle-unix-signals-correctly, reduce-lock-contention-in-applications
  version: '1.0'
  provenance: original
---

# Debug deadlocks in native code

End state: a written cycle ("T7 holds A, wants B; T9 holds B, wants A"), or proof that there is none and a wake-up was lost, plus a change that makes the cycle impossible.

## Workflow

1. **Capture before restarting.** Take two snapshots a few seconds apart, then a core:

   ```bash
   for i in 1 2; do
     gdb -p "$PID" -batch -ex 'thread apply all bt' > "stacks.$i.txt"
     sleep 5
   done
   gcore -o hang "$PID"
   ```

   Identical stacks mean blocked. Changing stacks mean livelock, slow progress or a spinning thread. On macOS use `sample PID` or `lldb -p PID`, then `bt all`.

2. **Set aside idle threads.** Pool workers in `pthread_cond_wait` at their queue loop are normal. Look for threads blocked in `__lll_lock_wait`, `futex_wait` or `pthread_mutex_lock` beneath application code.

3. **Read the owner.** glibc stores the owner's thread id:

   ```text
   (gdb) frame 3
   (gdb) p mutex.__data.__owner        # LWP number, matches "LWP n" in info threads
   (gdb) p ((pthread_mutex_t*)&my_std_mutex)->__data.__owner
   ```

   Follow owner to thread to the lock that thread wants, until you return to the start or reach a thread that is not waiting on a lock.

4. **Interpret where the chain ends.**

   | Chain ends at | Meaning |
   |---|---|
   | The starting thread | Lock-order cycle |
   | The same thread, one step | Relocking a non-recursive mutex, often through a callback |
   | A thread blocked on I/O or RPC | Not a deadlock: a lock is held across a slow call |
   | An LWP that no longer exists | Owner exited or was cancelled while holding it |
   | Owner 0 with waiters | Lost wake-up, freed or overwritten mutex |
   | No owner, all in condition waits | Predicate changed without the lock, or `notify_one` reached the wrong waiter |

5. **Fix the structure, not the timing.** Take both locks with `std::scoped_lock(a, b)`; define a global order and assert it in debug builds; or copy the data, unlock, and then call out. Never invoke user callbacks or destructors of unknown types under a lock.

## Cycles without two mutexes

- **fork in a threaded process**: the child has only the calling thread, so a mutex held by any other thread, including malloc's in some libcs, stays locked forever. Exec at once or use `posix_spawn`.
- **Signal handlers** calling `malloc`, `printf` or `syslog` relock what the interrupted thread holds.
- **Static initialisation**: `__cxa_guard_acquire` waits if two function-local statics initialise each other from two threads.
- **Loader lock**: joining a thread in a library destructor or in Windows `DllMain` while that thread needs the loader to exit.
- **Bounded queue**: a worker submits to its own full pool and waits for the result. No lock appears, only condition waits.
- **Reader lock taken twice**: harmless with glibc's reader-preferring default and fatal once a writer queues between the two on a writer-preferring lock.

## Pitfalls

- `std::mutex` relocked by its owner is undefined behaviour, not a guaranteed exception.
- Adding `try_lock` with a retry turns a deadlock into a livelock under load.
- Stacks without symbols mislead: the nearest exported name is printed. Load debug info for libc before trusting frame names.
- Attaching stops the process. A watchdog may kill it, so take the `gcore` first where a restart is automatic.

## Verify

- Run the tests under TSan with `TSAN_OPTIONS=detect_deadlocks=1:second_deadlock_stack=1`. It reports `lock-order-inversion` from the acquisition *order*, even when the run did not hang. `valgrind --tool=helgrind` does the same without recompiling.
- Write a test that forces the interleaving with a barrier between the two acquisitions. It must hang before the fix and pass after.
- Use a timeout that dumps all stacks in CI, so the next hang leaves evidence.

## References

- [GDB: debugging programs with multiple threads](https://sourceware.org/gdb/current/onlinedocs/gdb.html/Threads.html)
- [Helgrind manual](https://valgrind.org/docs/manual/hg-manual.html)
- [std::scoped_lock](https://en.cppreference.com/w/cpp/thread/scoped_lock)
