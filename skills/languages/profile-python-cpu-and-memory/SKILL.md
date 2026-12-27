---
name: profile-python-cpu-and-memory
description: Find what makes a Python process slow or large using sampling profilers, allocation tracking and the right clock, then prove the fix. Use when a script or service burns CPU, RSS climbs or never drops, cProfile blames the wrong function, a worker is OOM-killed, or you need to profile a live process without restarting it. Not for asyncio hangs.
license: MIT
metadata:
  subcategory: python
  technologies: python, py-spy, memray, tracemalloc
  stage: optimize
  level: mid
  environment: linux
  tools: py-spy, memray, profiling.sampling, tracemalloc
  outputs: flame graph, allocation report, before and after measurement
  related: diagnose-python-asyncio-deadlocks, choose-python-concurrency-model, profile-cpu-with-flame-graphs, profile-heap-growth, detect-performance-regressions-in-ci
  version: '1.0'
  provenance: original
---

# Profile Python CPU and memory

End state: a named line or call path accounts for most of the cost, and a repeat measurement under the same load shows it gone.

## Decisions

| Question | Tool |
|---|---|
| Where does a live process spend time, Python 3.15 or later | `python -m profiling.sampling attach PID` |
| Same, older versions or mixed native stacks on Linux | `py-spy record -p PID -o out.svg`, add `--native` |
| It is stuck right now | `py-spy dump --pid PID`, or `profiling.sampling dump PID` on 3.15 |
| Which lines own the peak memory | `memray run`, then `memray flamegraph` |
| What grew between two moments, no extra packages | `tracemalloc` snapshots with `compare_to` |
| How many times was this called | `cProfile`, for counts rather than times |

`cProfile` charges a fixed cost to every Python call but not to work inside C functions, so it exaggerates small helpers. Do not pick optimisation targets from it.

## Workflow

1. **Compare CPU time with wall time first**: `time python job.py`. If user plus system is far below real, the process is waiting, and a CPU flame graph will mislead you.
2. **Choose the clock deliberately.** The 3.15 sampler defaults to wall time and to the main thread only. Use `--mode cpu` for hot code, `--mode gil` to find which thread starves the others, and `-a` for every thread. py-spy does the opposite and hides idle threads unless you pass `--idle`.

   ```bash
   py-spy record --pid "$PID" --duration 60 --rate 100 --subprocesses -o cpu.svg
   python3.15 -m profiling.sampling attach -a --mode cpu -d 60 --flamegraph -o cpu.html "$PID"
   ```

3. **Get permission to attach.** Both tools read another process's memory. In a container that needs the `SYS_PTRACE` capability; on macOS it needs root.
4. **For memory, record allocations from the start** and read the peak:

   ```bash
   memray run --native -o run.bin job.py
   memray flamegraph run.bin
   memray stats run.bin
   ```

   The default flame graph shows what was alive at the high-water mark, which is what the OOM killer saw. Use `--temporary-allocations` when allocation churn is the CPU cost.
5. **To hunt a leak, disable the pooling allocator.** pymalloc keeps freed blocks, so `memray flamegraph --leaks` reports pool behaviour unless the run used `PYTHONMALLOC=malloc`.
6. **Change one thing and repeat with identical input.** Keep both recordings. The 3.15 sampler can render the difference with `--diff-flamegraph BASELINE`, given a baseline saved with `--binary`.

## Pitfalls

- **RSS that never falls is often not a leak.** Memory returns to the operating system only when a whole arena is empty, and glibc keeps its own free lists. If the second identical batch does not raise the peak, there is no leak. Recycle workers (`max_requests`, `max_tasks_per_child`) or load `jemalloc`.
- **`sys.getsizeof` is shallow.** A list of a million dicts reports only the pointer array.
- **`tracemalloc` cannot see everything.** It misses C extensions that call `malloc` directly, and it slows allocation noticeably, so do not leave it on in production.
- **Fork plus reference counts.** Reading an object writes its refcount, so preloaded data in forked workers gradually becomes private memory. Call `gc.freeze()` in the parent before forking; it helps with the collector's writes, not with refcounts.
- **Exceptions stored for later** retain every frame's locals through `__traceback__`.
- **pandas and NumPy views** keep the whole base array alive. A 10-row slice may be holding gigabytes until you call `.copy()`.

## Verify

- Run the same workload several times before and after, and compare medians of wall time and of peak RSS from `/usr/bin/time -v` (Linux) or `/usr/bin/time -l` (macOS).
- The previously dominant frame has shrunk in the new graph. If total time did not move, you optimised something off the critical path.
- For a leak fix, plot RSS across at least ten iterations and confirm that it plateaus.

## References

- [profiling.sampling](https://docs.python.org/3.15/library/profiling.sampling.html)
- [py-spy](https://github.com/benfred/py-spy)
- [memray: Python allocators](https://bloomberg.github.io/memray/python_allocators.html)
- [tracemalloc](https://docs.python.org/3/library/tracemalloc.html)
