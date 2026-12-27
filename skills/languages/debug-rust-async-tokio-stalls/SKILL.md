---
name: debug-rust-async-tokio-stalls
description: Find why a Tokio service hangs, stops making progress or shows latency spikes at low CPU. Use when tasks never complete, timeouts fire late, a select! loop deadlocks on an async mutex, block_in_place panics, everything freezes under load but recovers, or shutdown hangs. Not for ownership errors at compile time; see resolve-rust-borrow-checker-designs.
license: MIT
metadata:
  subcategory: rust
  technologies: rust, tokio
  stage: debug
  level: senior
  environment: backend service
  tools: tokio-console, gdb, tokio runtime metrics
  outputs: identified stall cause, fix, regression test
  related: debug-heisenbugs-and-intermittent-failures, profile-off-cpu-waits, diagnose-python-asyncio-deadlocks, coordinate-graceful-shutdown, resolve-rust-borrow-checker-designs
  version: '1.0'
  provenance: original
---

# Debug Rust async Tokio stalls

End state: the stall is attributed to a blocked worker, an async deadlock or resource exhaustion, with evidence, and a test reproduces it on a small runtime.

## Workflow

1. **Decide which stall this is** before changing code.

   | Observation | Likely cause |
   |---|---|
   | Timers fire late, all requests slow together | Workers blocked by synchronous code |
   | Some tasks stuck forever, others healthy, CPU idle | Async deadlock: lock held across `.await`, full bounded channel, futurelock |
   | Only file, DNS or `spawn_blocking` work hangs | Blocking pool exhausted (512 threads by default) |
   | Hang only at exit | Runtime drop waiting for a running blocking task |

2. **Take thread stacks while stalled**: `gdb -p PID -batch -ex 'thread apply all bt'`. A worker thread (named `tokio-rt-worker` in current releases, `tokio-runtime-w` as truncated by Linux in older ones) inside `std::sync::Mutex::lock`, a synchronous client or a compute loop is the answer. If every worker is parked in `epoll_wait` or a futex, the runtime is idle and the bug is an async wait.
3. **For async waits, get task state.** `tokio-console` needs the `console-subscriber` crate and `RUSTFLAGS="--cfg tokio_unstable"`; sort by busy time and read its warnings, which include tasks that lost their waker. On Linux x86-64 or AArch64, `Handle::dump()` with the `taskdump` feature prints a trace per task. Wrap the call in a timeout, since a blocked worker blocks the dump as well.
4. **Watch runtime metrics continuously.** `Handle::metrics()` exposes `global_queue_depth()` and `num_alive_tasks()` on stable builds. Growing alive tasks with a flat request rate is a task leak.
5. **Fix by category**: move blocking work to `spawn_blocking`, or to `rayon` with a oneshot reply when it is CPU-bound; narrow guard scopes; put a timeout on each external await.

## Pitfalls

- **Futurelock in `select!`.** Selecting on `&mut fut` and then awaiting the same mutex in another branch deadlocks: `fut` may own a place in the lock's queue but is no longer polled. Give the future its own task, or do not await inside the branch. The same shape occurs with `FuturesUnordered` and bounded channels.
- **`std::sync::MutexGuard` across `.await`** is caught by the compiler only when the future must be `Send`. On `LocalSet` or `current_thread` it compiles and deadlocks; enable `clippy::await_holding_lock`.
- **`#[tokio::test]` uses a single-threaded runtime.** It hides races and exposes blocking that production absorbs. Use `flavor = "multi_thread", worker_threads = 2` as a second configuration.
- **`timeout()` cannot interrupt a future that never yields.** It is checked only when the task is polled again, which is why timeouts "do not fire".
- **`block_in_place` panics on `current_thread`**, and it still occupies every future joined in the same task.
- **`spawn_blocking` cannot be cancelled** once started. Dropping the handle leaves it running, and shutdown waits; use `Runtime::shutdown_timeout`.
- **`tokio::fs` and `lookup_host` share the blocking pool** with your own jobs. Long-running blocking loops belong on a dedicated `std::thread`.

## Verify

- The reproduction runs with `worker_threads = 1` under `tokio::time::timeout`, fails before the fix and passes 1,000 iterations after it.
- Add a watchdog: a task that sleeps 100 ms and records the overshoot. Under load test its p99 stays within a few milliseconds.
- Send SIGTERM during traffic. The process exits inside the configured grace period.

## References

- [Tokio: bridging with sync code and spawn_blocking](https://docs.rs/tokio/latest/tokio/task/index.html#blocking-and-yielding)
- [Tokio Handle::dump requirements](https://docs.rs/tokio/latest/tokio/runtime/struct.Handle.html)
- [Oxide RFD 609: Futurelock](https://rfd.shared.oxide.computer/rfd/0609)
- [tokio-console](https://github.com/tokio-rs/console)
