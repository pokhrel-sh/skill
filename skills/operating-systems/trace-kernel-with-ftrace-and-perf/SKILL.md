---
name: trace-kernel-with-ftrace-and-perf
description: Answer where kernel time or latency goes using ftrace, tracepoints, dynamic probes and perf, with bounded overhead. Use when CPU is high in system time, a syscall is occasionally slow, wakeups are delayed, or perf shows only hex addresses or [unknown]. Not for user-space function profiling or PMU event interpretation; see interpret-hardware-performance-counters.
license: MIT
metadata:
  subcategory: linux
  technologies: linux, ftrace, perf, trace-cmd
  stage: debug
  level: senior
  environment: linux
  tools: perf, trace-cmd, rtla, bpftrace
  outputs: annotated trace, latency histogram, off-cpu analysis
  related: interpret-hardware-performance-counters, trace-syscalls-with-strace, diagnose-latency-spikes, tune-linux-kernel-parameters
  version: '1.0'
  provenance: original
---

# Trace the kernel with ftrace and perf

End state: a trace that names the kernel function, lock or wait responsible, taken without disturbing the workload enough to change the answer.

## Decisions

| Question | Tool |
|---|---|
| Where is on-CPU system time? | `perf record -a -g -F 99`, then `perf report --no-children` |
| Why was this one call slow? | `function_graph` on that syscall's entry function |
| Why was the thread not running? | `perf sched timehist`, or `sched_switch` with stacks |
| How is latency distributed? | A `hist` trigger or `bpftrace`, aggregated in the kernel |
| Which lock is contended? | `perf lock contention -a -b sleep 10` |
| Is the hardware or an interrupt stealing time? | `rtla osnoise` / `rtla timerlat` |

## Workflow

1. **Split on-CPU from off-CPU first.** `perf trace -s -p PID sleep 10` gives per-syscall counts and durations with far less overhead than `strace`. Long duration with little system time means waiting; a CPU profile will show nothing useful.
2. **Check that the function is traceable**: `grep -w FUNC /sys/kernel/tracing/available_filter_functions`. Static functions are frequently inlined and absent.
3. **Record a narrow function graph**:

   ```bash
   trace-cmd record -p function_graph -g vfs_write --max-graph-depth 6 -P "$PID"  # Ctrl-C to stop
   trace-cmd report | less
   ```

   Markers in front of a duration: `+` over 10 us, `!` over 100 us, `#` over 1 ms.
4. **Show return values** with `echo 1 > /sys/kernel/tracing/options/funcgraph-retval` (kernel 6.5 or newer with the config option). It finds the function that first returned an error without adding a probe per level.
5. **Aggregate in the kernel once you know the event**, for instance a size histogram:

   ```bash
   cd /sys/kernel/tracing/events/block/block_rq_issue
   echo 'hist:keys=bytes.log2:vals=hitcount' > trigger
   cat hist; echo '!hist:keys=bytes.log2:vals=hitcount' > trigger
   ```

6. **Add a dynamic probe for an argument**: `perf probe --add 'tcp_sendmsg size'`, or an fprobe event, which reads arguments by name through BTF.
7. **Clean up**: `trace-cmd reset` and `perf probe --del '*'`. Tracers stay active after your shell exits.

## Pitfalls

- **Unfiltered `function` tracing** slows a busy machine dramatically and overwrites its ring buffer within milliseconds. Set the filter before `current_tracer`.
- **Reading `trace_pipe` consumes events**; a second reader sees nothing. `trace` does not consume.
- **`LOST n EVENTS`** means the gap may contain your answer. Raise `buffer_size_kb`, which is per CPU, or filter harder.
- **function_graph durations include time asleep** unless `sleep-time` is off, so a 200 ms function may have used 5 us of CPU.
- **`[unknown]` frames**: user code without frame pointers. Kernel stacks use ORC and are fine. Hex-only kernel symbols mean `kernel.kptr_restrict` or insufficient privileges.
- **In many VMs there is no PMU**; perf falls back to a timer and cannot see code that runs with interrupts disabled, so samples pile up on the function that re-enables them.

## Verify

- Run the workload with and without tracing and compare its throughput. If the difference exceeds the effect you study, narrow the trace.
- The durations of the children explain most of the parent. A large unexplained remainder points at inlined code or a preemption.
- Confirm the hypothesis by changing the suspected input and watching the histogram move, not only by reading one slow sample.
- `cat /sys/kernel/tracing/current_tracer` says `nop` when you leave.

## References

- [ftrace](https://docs.kernel.org/trace/ftrace.html)
- [Event histograms](https://docs.kernel.org/trace/histogram.html)
- [Timerlat tracer](https://docs.kernel.org/trace/timerlat-tracer.html)
- [perf wiki tutorial](https://perfwiki.github.io/main/tutorial/)
