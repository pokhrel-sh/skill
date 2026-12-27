---
name: profile-cpu-with-flame-graphs
description: Sample CPU stacks in production or a load test and read the flame graph to find what to change. Use when a service burns CPU and nobody knows where, when a flame graph shows [unknown] frames or broken stacks, when comparing profiles before and after a release, or when perf is refused inside a container. Not for time spent waiting; see profile-off-cpu-waits.
license: MIT
metadata:
  subcategory: cpu
  technologies: perf, async-profiler, py-spy, pprof
  stage: optimize
  level: mid
  environment: linux
  tools: perf, flamegraph, async-profiler, py-spy
  outputs: flame graph, ranked hot paths, differential profile
  related: profile-off-cpu-waits, interpret-hardware-performance-counters, reduce-allocation-rate, profile-go-with-pprof-and-trace, profile-python-cpu-and-memory
  version: '1.0'
  provenance: original
---

# Profile CPU with flame graphs

Leave with one ranked list: which call paths take what share of CPU, and what the service would gain if each vanished.

## Baseline

Before profiling, write down CPU seconds per request (CPU usage divided by throughput) at a known load. That is the number to improve; percentages in a profile always sum to 100 however fast the code becomes.

Confirm the process really is on CPU. If it uses 0.3 cores and is slow, this is the wrong tool.

## Workflow

1. **Sample at 99 Hz under real load**, 30 to 60 seconds. The odd number avoids running in step with timers that fire at 100 Hz.

   ```bash
   perf record -F 99 -g -p "$PID" -- sleep 30
   perf script | ./stackcollapse-perf.pl | ./flamegraph.pl > cpu.svg
   ```

   Per runtime: `asprof -d 30 -f cpu.html PID` for the JVM, `py-spy record -d 30 -o cpu.svg --pid PID` for Python, `/debug/pprof/profile?seconds=30` for Go.
2. **Check stack quality first.** Every tower should rest on `main` or a thread entry. Towers that start halfway mean broken unwinding, so widths near the base are wrong.
3. **Read width, ignore horizontal order.** The x axis is sorted alphabetically, not by time. Look for wide plateaus on top (self time) and for wide middle frames whose children are many and thin (a caller doing something too often).
4. **Search for the same leaf in many towers** (`memcpy`, `malloc`, JSON encode, regex compile). Each looks small; the search box shows the combined share.
5. **Estimate before changing**: removing a path that takes 20% gives at most 1.25 times the throughput.
6. **Change one thing and take a differential graph** with `difffolded.pl before.folded after.folded | flamegraph.pl`. Red has grown, blue has shrunk.

## Decisions: stack unwinding

| Method | Use when |
|---|---|
| Frame pointers (`-g`) | Built with `-fno-omit-frame-pointer`; lowest overhead |
| `--call-graph dwarf` | No frame pointers. Copies 8 KB of stack per sample by default, so deep stacks are cut and files are large |
| `--call-graph lbr` | Recent Intel, shallow stacks |

For JVM perf use `-XX:+PreserveFramePointer`; for Node `--perf-basic-prof`; for Python 3.12 and later `-X perf`.

## Pitfalls

- **Inlining hides callers.** Java needs `-XX:+DebugNonSafepoints` to attribute samples inside inlined code correctly. Profilers that stop only at safepoints blame the wrong method altogether.
- **Containers**: symbols are resolved with the host's view of files. Run perf in the container's mount namespace or record symbols there. "No permission" is `kernel.perf_event_paranoid` or missing `CAP_PERFMON`.
- **A garbage collector as the widest tower** means the allocation rate is the target, not the collector.
- **Kernel frames that dominate** (`copy_user`, `tcp_sendmsg`) point to many small system calls.
- **Averages hide phases.** A 60 s profile of a job with three stages is a blend; profile each stage.

## Verify

- Unknown frames are below about 5% of samples.
- CPU seconds per request, same load, before and after, moved by roughly the predicted amount.
- The targeted frame is narrower in the differential graph and nothing else has grown to match.
- p99 and memory did not worsen, since caching often swaps CPU for them.

## References

- [Brendan Gregg: CPU flame graphs](https://www.brendangregg.com/FlameGraphs/cpuflamegraphs.html)
- [perf-record manual](https://man7.org/linux/man-pages/man1/perf-record.1.html)
- [async-profiler](https://github.com/async-profiler/async-profiler)
