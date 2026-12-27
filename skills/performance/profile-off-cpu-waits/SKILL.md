---
name: profile-off-cpu-waits
description: Find where threads spend time blocked on locks, I/O, sleeps or the run queue when CPU use is low but work is slow. Use when a request takes seconds while the process is nearly idle, when a CPU profile looks empty or healthy, when adding threads does not help, or when a batch job uses a fraction of one core. Not for hot code; see profile-cpu-with-flame-graphs.
license: MIT
metadata:
  subcategory: cpu
  technologies: ebpf, bcc, async-profiler, go
  stage: debug
  level: senior
  environment: linux
  tools: offcputime, perf, async-profiler, py-spy
  outputs: wall-time breakdown, off-CPU flame graph, before and after wait time
  related: profile-cpu-with-flame-graphs, reduce-lock-contention-in-applications, diagnose-disk-io-bottlenecks, trace-syscalls-with-strace, analyze-tail-latency
  version: '1.0'
  provenance: original
---

# Profile off-CPU waits

Account for the wall-clock time a CPU profiler cannot see, and name the event each blocked thread was waiting for.

## Baseline

For a command, `time ./job` already splits the problem: real minus (user plus sys) divided by busy threads is blocked time. For a running service, take a fixed request mix and record latency, CPU seconds per request and concurrency.

Then separate the two reasons for not running:

```bash
cat /proc/$PID/schedstat          # ns on CPU, ns waiting for a CPU, timeslices
grep ctxt_switches /proc/$PID/status
```

- **High second value or mostly nonvoluntary switches**: the thread is ready but has no CPU. Causes are too few cores, cgroup throttling or neighbours. Blocking analysis will not help.
- **Mostly voluntary switches**: it blocks by its own action. Continue.

These files cover one thread; for the rest look under `/proc/$PID/task/`.

## Workflow

1. **Start with what the runtime offers**, since it knows about its own locks and green threads:
   - JVM: `asprof -e wall -t -d 30 -f wall.html PID`
   - Go: the block and mutex profiles, after `runtime.SetBlockProfileRate` and `SetMutexProfileFraction`; plus `go tool trace`
   - Python: `py-spy record --idle`, or `py-spy dump` three times a second apart
2. **System view with eBPF**:

   ```bash
   offcputime-bpfcc -df -p "$PID" 30 > off.folded
   ./flamegraph.pl --color=io --countname=us < off.folded > off.svg
   ```

   Newer perf has `perf record --off-cpu` for the same purpose; it unwinds by frame pointer only.
3. **Subtract idle threads.** Pool workers waiting for a task, timers and accept loops always dominate the picture. Filter to threads handling the slow request, or to stacks that contain your handler.
4. **Name the wait from its stack**: `futex` is a lock or condition variable, `epoll_wait` with your code above it is a downstream reply, `io_schedule` is disk, `nanosleep` is a sleep someone wrote.
5. **Follow the waker.** For a futex, the blocked stack shows the victim. `offwaketime-bpfcc` or the runtime's lock profile shows who held it.
6. **Fix by kind**: run waits in parallel, batch them, shrink the critical section, or remove the sleep.

## Pitfalls

- **Off-CPU totals exceed wall time**, because they add up across threads. Compare with thread count times duration.
- **Tracing every context switch costs.** At hundreds of thousands per second the tracer slows the target. Set a minimum with `-m` in microseconds and keep runs short.
- **Async runtimes** hide the logical wait: the worker sits in `epoll_wait` whatever the request awaits. Use spans or the runtime's own task tools there.
- **`iowait` in top** counts idle CPUs with outstanding I/O. A busy machine can show zero while threads are stuck on disk.
- **Connection pool acquisition** looks like a plain condition variable. Check pool metrics before blaming the database.

## Verify

- On-CPU, runnable and blocked time add up to the request's wall time within about 10%.
- After the change, blocked time in the targeted stack falls and latency falls by a similar amount. If latency stays, that wait ran in parallel with a longer one.
- Repeat at twice the concurrency to see whether the wait has turned into a queue.

## References

- [Brendan Gregg: off-CPU analysis](https://www.brendangregg.com/offcpuanalysis.html)
- [bcc: offcputime examples](https://github.com/iovisor/bcc/blob/master/tools/offcputime_example.txt)
- [Go: block and mutex profiles](https://pkg.go.dev/runtime/pprof)
