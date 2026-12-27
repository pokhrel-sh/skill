---
name: record-and-replay-with-rr
description: Capture an intermittent native failure once with rr and debug it backwards deterministically with reverse execution and watchpoints. Use when a crash or corruption appears in one run out of many, the cause lies long before the symptom, a CI-only failure needs a portable trace, or rr reports missing hardware counters or perf_event_paranoid. Linux only. Not for data races that need true parallelism; see debug-data-races.
license: MIT
metadata:
  subcategory: debugging
  technologies: rr, gdb, c, c++, rust, linux
  stage: debug
  level: senior
  environment: linux
  tools: rr, gdb
  outputs: recorded trace, root cause from reverse execution
  related: debug-with-gdb-and-lldb, debug-data-races, find-memory-bugs-with-sanitizers, fix-flaky-tests, debug-native-crashes-from-core-dumps
  version: '1.0'
  provenance: original
---

# Record and replay with rr

End state: one failing execution is stored as a trace, and the write that caused the failure is found by running backwards from the symptom.

## Discover

- rr needs hardware performance counters. Intel since Nehalem works, as do certain AMD Zen and AArch64 cores. In a VM the hypervisor must expose the counters; many cloud instance types do not, and Xen does not work. `perf stat -e branches true` printing `<not supported>` means rr will fail there.
- `sysctl kernel.perf_event_paranoid` must be 1 or lower.
- On Zen, rr asks you to disable an optimisation. Run its `scripts/zen_workaround.py` as root after every boot and resume.
- In Docker add `--cap-add=SYS_PTRACE` and a seccomp profile that permits `perf_event_open` and `ptrace`.

## Workflow

1. **Record until it fails.** Chaos mode randomises scheduling and finds many ordering bugs that a normal single-core schedule never shows:

   ```bash
   for i in $(seq 500); do
     rr record --chaos ./test_binary --filter=Flaky || break
   done
   ```

   Delete good traces as you go; they are kept in `~/.local/share/rr` and add up quickly.

2. **Confirm** that the trace replays: `rr replay -a` runs without a debugger and prints the same output, addresses included.
3. **Go to the end and work backwards**:

   ```text
   $ rr replay -e
   (rr) bt
   (rr) p node->next                  # bad value, say 0x4141414141414141
   (rr) watch -l node->next
   (rr) reverse-continue              # stops at the write that put it there
   (rr) bt
   ```

   Repeat from the new position: why did that code have this pointer? Two or three hops usually reach the origin. Addresses are identical in each replay, so breakpoints on a literal address stay valid.
4. **Mark places.** `when` prints the current event number, `checkpoint` saves a position and `restart N` returns to it. `rr replay -g EVENT` starts at an event; `rr -M replay` (the flag precedes the subcommand) tags program output with event numbers, so you can jump to a log line.
5. **Multi-process programs**: `rr ps` lists the recorded processes, and `rr replay -p PID` attaches after its exec, `-f PID` after a fork.
6. **Share it**: `rr pack` copies the needed files into the trace directory. The replay machine needs a compatible CPU. If the recording machine is newer, record with `--disable-avx-512` or masked CPUID features. A trace contains all program input, including secrets.

## Limits

- All threads run on **one core**. Races through interleaving are found; those that need two cores at once, or weak memory ordering, cannot occur under rr.
- Typical overhead is modest for mostly single-threaded programs and roughly the lost parallelism for others. Expect programs that spin-wait to be very slow.
- It cannot record a process that shares memory with an unrecorded one, nor most GPU driver use. New system calls may be unsupported until rr is updated.

## Pitfalls

- Rebuilding the binary after recording invalidates an unpacked trace, since it may refer to the original file.
- Attaching to a running process is not supported; it has to start under rr.
- `reverse-continue` stops at a signal first when starting at a crash. Issue it again.
- Calling a function from the debugger runs in a temporary copy, so its side effects are discarded.
- Compiler optimisation still hides variables. Record a `-Og` build if it also fails.
- A program behaves differently if it checks `RUNNING_UNDER_RR`.

## Verify

- Explain the chain from cause to symptom with event numbers for each hop, so that a colleague can follow it in the same trace.
- After the fix, run the chaos loop for several times the number of iterations that originally produced one failure.
- Replay on a second machine before attaching a trace to a bug report.

## References

- [rr usage wiki](https://github.com/rr-debugger/rr/wiki/Usage)
- [rr project](https://rr-project.org/)
- [Engineering Record And Replay For Deployability](https://arxiv.org/abs/1705.05937)
