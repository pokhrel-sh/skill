---
name: diagnose-python-asyncio-deadlocks
description: Find why an asyncio program hangs or stops responding and tell a blocked event loop from tasks waiting on each other. Use when await never returns, "Task was destroyed but it is pending" or "Task exception was never retrieved" appears, run_coroutine_threadsafe().result() freezes, an asyncio.Lock or Queue.join never completes, or timeouts fire late.
license: MIT
metadata:
  subcategory: python
  technologies: python, asyncio
  stage: debug
  level: senior
  environment: any
  tools: python -m asyncio, py-spy
  outputs: await graph or stack evidence, fix, regression test with timeout
  related: choose-python-concurrency-model, debug-rust-async-tokio-stalls, avoid-csharp-async-deadlocks, diagnose-node-event-loop-blocking, profile-python-cpu-and-memory
  version: '1.0'
  provenance: original
---

# Diagnose Python asyncio deadlocks

End state: the hang is explained by a stack or an await graph from the stuck process, and a test with a timeout reproduces it.

## Workflow

1. **Look before restarting.** On Python 3.14+:

   ```bash
   sudo python3 -m asyncio pstree "$PID"
   sudo python3 -m asyncio ps "$PID"
   ```

   `pstree` prints each task with its coroutine stack nested under whichever task awaits it, and reports a cycle in the await graph as an error. It reads the memory of the target without running code there, needs ptrace-level permission, and should be run with the same Python version as the target. On older versions use `py-spy dump --pid PID`, which shows threads but not suspended tasks.
2. **Branch on what the loop thread is doing.**

   | Loop thread | Meaning | Next |
   |---|---|---|
   | In `select` or `epoll` | Loop healthy, tasks wait for something that never comes | Step 3 |
   | In your code, `requests`, `time.sleep`, a lock, or DNS | Loop blocked | Step 4 |

3. **Waiting tasks.** Common shapes:
   - `asyncio.Lock` acquired twice by one task. It is not re-entrant.
   - `queue.join()` after a consumer died, or skipped `task_done()` on an exception. Put it in `finally`.
   - A bounded queue whose producer and consumer are the same task.
   - A semaphore held while awaiting a child that needs the same semaphore. This appears only when concurrency reaches the limit.
   - A worker task that failed silently: nobody awaited it, so the exception is logged only when the task is garbage collected.
4. **Blocked loop.** Set `PYTHONASYNCIODEBUG=1` in staging; callbacks over 100 ms are logged (`loop.slow_callback_duration`). Move blocking calls to `asyncio.to_thread`.
5. **Restructure** with `asyncio.TaskGroup` (3.11+), so a failed worker cancels its siblings and the error surfaces, and put `asyncio.timeout()` around each external wait.

## Pitfalls

- **`run_coroutine_threadsafe(coro, loop).result()` called on the loop's own thread** waits for itself. It is safe only from another thread, and should be given a timeout there.
- **The default executor is shared and small**: `min(32, cpus + 4)` threads. `to_thread`, `run_in_executor(None, ...)` *and* `loop.getaddrinfo` use it. When long jobs fill it, name resolution stalls and every new connection hangs. Give long jobs their own executor.
- **`threading.Lock` held across an `await`** freezes the loop the moment a second task tries to take it.
- **The loop holds only weak references to tasks.** A fire-and-forget `create_task` can vanish midway. Keep it in a set and discard it in a done callback, or use a task group.
- **`except Exception` in a loop does not catch `CancelledError`**, but a bare `except:` or `except BaseException` does, and then shutdown or `timeout()` never completes. Re-raise it.
- **`asyncio.timeout` cannot interrupt a blocked loop.** Late timeouts are evidence for step 4.
- **`gather` without `return_exceptions`** raises the first error while the others keep running unowned, holding their locks and connections.
- **`asyncio.run` can hang on exit** waiting for executor threads that never finish.

## Verify

- The regression test wraps the scenario in `asyncio.timeout(2)` and fails on the old code. Run it with concurrency at limit + 1, where semaphore deadlocks appear.
- Add a heartbeat task that sleeps 0.1 s and exports the overshoot. In a load test the maximum stays below your latency budget.
- Run the test suite with `python -X dev`; there are no "never retrieved" or "was destroyed" messages.

## References

- [Developing with asyncio](https://docs.python.org/3/library/asyncio-dev.html)
- [asyncio command-line introspection tools](https://docs.python.org/3/library/asyncio-tools.html)
- [Coroutines and tasks](https://docs.python.org/3/library/asyncio-task.html)
- [py-spy](https://github.com/benfred/py-spy)
