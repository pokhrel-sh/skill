---
name: reduce-lock-contention-in-applications
description: Measure and remove mutex, monitor and spinlock contention inside a process so throughput scales with cores. Use when adding threads makes a program slower, when CPUs sit idle while threads queue, when profiles show futex, pthread_mutex_lock or synchronized blocks, or when system time rises with concurrency. Not for database row or table locks; see resolve-lock-contention.
license: MIT
metadata:
  subcategory: cpu
  technologies: java, go, cpp, linux
  stage: optimize
  level: senior
  environment: any
  tools: perf lock, async-profiler, pprof
  outputs: contention ranking, redesigned critical section, scaling curve
  related: profile-off-cpu-waits, use-atomics-and-memory-ordering, implement-lock-free-queues, resolve-lock-contention, optimize-cpp-cache-locality
  version: '1.0'
  provenance: original
---

# Reduce lock contention in applications

Success is a throughput curve that keeps rising with threads, not a program without locks.

## Baseline

Run a fixed workload at 1, 2, 4, 8, 16 and 32 threads and record throughput and CPU utilisation. The shape identifies the problem:

- Flat, with idle CPUs: threads sleep on a lock.
- Falling, with busy CPUs: spinning or cache-line bouncing.
- Flat, with one core at 100%: a single serial stage, such as a dispatcher or logger. No lock change will fix that.

If 5% of the work is serial, the ceiling is 20 times at any thread count. Compute this before promising anything.

## Workflow

1. **Rank locks by total wait time**, not by number of acquisitions:
   - Linux native: `perf lock contention -ab -- sleep 10` (needs a kernel with BPF support)
   - JVM: `asprof -e lock -d 30 -f lock.html PID`, or Flight Recorder's `jdk.JavaMonitorEnter`
   - Go: `runtime.SetMutexProfileFraction(100)`, then `go tool pprof` on `/debug/pprof/mutex`. It reports the stack that **released** the lock, so the culprit is shown, not the victims.
2. **Look at what happens while it is held.** Logging, allocation, hashing, callbacks and any I/O can usually move out. Prepare before, swap a pointer inside, clean up after.
3. **Then reduce sharing**, in this order:
   1. Remove shared state: per-thread accumulators merged on read.
   2. Shard by key, starting with a few times the core count.
   3. Read-mostly data: publish immutable snapshots through an atomic pointer.
   4. Only then change the lock type.
4. **Re-run the curve.** The next lock in the ranking appears once the first is gone.

## Decisions

- **Reader-writer locks** help when read sections are long, tens of microseconds or more. For short ones every reader still writes the shared counter, and they can lose to a plain mutex.
- **Spinlocks** in user space are justified only for sections of nanoseconds on dedicated cores. If the holder is descheduled, every waiter burns a full timeslice.
- **Concurrent maps** solve single operations. `get` followed by `put` still needs `computeIfAbsent` or its equivalent, whose function runs under a bin lock, so keep it short.

## Pitfalls

- **False sharing imitates contention without a lock.** Independent counters in one 64-byte line bounce between cores. `perf c2c record` and `perf c2c report` show it; pad or align to 64 bytes, 128 on Apple silicon.
- **Hidden locks**: the memory allocator, `stdout`, random number generators, date formatters, metrics registries and class loading.
- **Lock convoys** persist after the original cause has gone. A fair lock makes this worse, since each handoff needs a context switch.
- **Splitting one lock into two** creates deadlock risk. Write down an acquisition order.
- **Python threads** on a standard build contend on the global interpreter lock for pure-Python work. Use processes or a free-threaded build.

## Verify

- Total wait time for the targeted lock has fallen by the amount expected, and the throughput curve at 1 to 32 threads has shifted up. Single-thread speed must not regress.
- Run the thread sanitizer or the platform's race detector on the new design.
- Test with more runnable threads than cores, where holders get preempted.
- p99 latency improved as well; sharding sometimes raises throughput while one hot shard still queues.

## References

- [perf-lock manual](https://man7.org/linux/man-pages/man1/perf-lock.1.html)
- [Go diagnostics: profiling](https://go.dev/doc/diagnostics)
- [perf-c2c manual](https://man7.org/linux/man-pages/man1/perf-c2c.1.html)
