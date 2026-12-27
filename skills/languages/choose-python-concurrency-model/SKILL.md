---
name: choose-python-concurrency-model
description: Decide between asyncio, threads, processes, subinterpreters and free-threaded Python from measured workload behaviour. Use when adding threads does not speed up CPU work, multiprocessing is slower than a loop or hangs after fork, thousands of connections must be handled, NumPy jobs oversubscribe cores, or someone proposes the no-GIL build. Not for an event loop that is already stuck; see diagnose-python-asyncio-deadlocks.
license: MIT
metadata:
  subcategory: python
  technologies: python
  stage: design
  level: mid
  environment: any
  tools: py-spy, python
  outputs: concurrency decision with measurements, worker sizing, prototype benchmark
  related: diagnose-python-asyncio-deadlocks, profile-python-cpu-and-memory, implement-backpressure, adopt-java-virtual-threads
  version: '1.0'
  provenance: original
---

# Choose a Python concurrency model

End state: one model chosen from a measurement of where time goes, sized to the machine, with the simple sequential version kept as the reference.

## Workflow

1. **Measure the sequential program.** Compare CPU time with wall time: `/usr/bin/time -p python job.py`. A `user` value near `real` means CPU-bound; far below means waiting. Then use `py-spy record --gil` to see how much CPU time holds the GIL. NumPy, compression, hashing and most database drivers release it.
2. **Try the cheap exits**: a vectorised expression, a bulk query, or a better algorithm often beats eight cores.
3. **Pick from the table**, build the smallest prototype on real data, and compare with step 1.
4. **Size it.** For CPU work begin with one worker per *allowed* core. For waiting work, begin with the downstream's limit, not a core count.

## Decisions

| Workload | Choose | Because |
|---|---|---|
| Thousands of sockets, async libraries available | `asyncio` with `TaskGroup` and a semaphore | Cheap tasks, explicit switch points |
| Tens to a few hundred blocking calls, sync libraries | `ThreadPoolExecutor` | No rewrite; the GIL is released while waiting |
| CPU-bound pure Python, small arguments, long tasks | `ProcessPoolExecutor` | Real parallelism; safest compatibility |
| CPU-bound C or NumPy code that releases the GIL | Threads | Shares memory without pickling |
| CPU-bound with large shared state | Free-threaded build, or `multiprocessing.shared_memory` | Avoids copying |
| Isolated CPU tasks with lower start-up cost | `InterpreterPoolExecutor` (3.14+) | One GIL per interpreter; extension support varies |

**Free-threaded Python** is officially supported from 3.14 but remains a separate build. Single-thread overhead averages from about 1% to 8% depending on platform, according to the documentation. Importing an extension that has not declared support switches the GIL back on; check `sys._is_gil_enabled()` *after* all imports. Existing races that the GIL made rare become common.

## Pitfalls

- **Sending one small item per process task** costs more in pickling than the work itself. Set `chunksize` in `executor.map`; tasks should last at least tens of milliseconds.
- **Fork plus threads deadlocks.** A lock held by another thread at fork time stays locked in the child. Python 3.14 changed the Linux default from `fork` to `forkserver`; on earlier versions pass `mp_context=multiprocessing.get_context("spawn")`. The switch breaks code relying on inherited globals, and scripts without an `if __name__ == "__main__":` guard.
- **`os.cpu_count()` ignores container CPU quotas.** A pod limited to 2 CPUs on a 64-core host starts 64 workers. `os.process_cpu_count()` (3.13) respects affinity but not quotas, so pass the number explicitly.
- **Nested parallelism.** Eight processes each running an eight-thread BLAS use 64 threads. Set `OMP_NUM_THREADS=1` before importing NumPy in the workers.
- **`executor.map` submits everything at once**, so a huge generator is consumed into memory. Submit in windows; Python 3.14 adds a `buffersize` argument.
- **Wrapping blocking calls in `async def`** gives no concurrency and blocks everybody. Mixing models needs an explicit bridge, `asyncio.to_thread`.
- **A killed worker breaks the whole pool** with `BrokenProcessPool`, typically from the OOM killer. Reduce workers or use `max_tasks_per_child`.

## Verify

- Plot throughput for 1, 2, 4 and 8 workers. If the curve is flat after 2, the bottleneck is elsewhere; do not ship 8.
- Results equal the sequential reference on the same input, sorted if order is not guaranteed.
- Interrupt with Ctrl+C and kill one worker. The parent exits with an error and leaves no orphan processes.
- Peak memory for the entire process tree fits the limit, not just the parent.

## References

- [concurrent.futures](https://docs.python.org/3/library/concurrent.futures.html)
- [Python support for free threading](https://docs.python.org/3/howto/free-threading-python.html)
- [multiprocessing contexts and start methods](https://docs.python.org/3/library/multiprocessing.html#contexts-and-start-methods)
