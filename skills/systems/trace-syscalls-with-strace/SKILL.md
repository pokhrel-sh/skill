---
name: trace-syscalls-with-strace
description: Use strace to see what a Linux process asks the kernel for, find failing or slow calls, and inject faults to test error handling. Use when a program fails with a vague error, hangs at startup, reads the wrong config file, is slow without CPU use, or you need to test ENOSPC or EINTR paths. Not for wide production tracing; see trace-kernel-with-ftrace-and-perf.
license: MIT
metadata:
  subcategory: debugging
  technologies: linux, strace
  stage: debug
  level: mid
  environment: linux
  tools: strace
  outputs: annotated trace, identified failing or slow call
  related: trace-kernel-with-ftrace-and-perf, profile-off-cpu-waits, debug-with-gdb-and-lldb, investigate-macos-internals-with-system-tools, configure-seccomp-and-landlock
  version: '1.0'
  provenance: original
---

# Trace system calls with strace

End state: the specific call, argument and errno behind the symptom, taken from a trace narrow enough to read.

## Workflow

1. Write to files, follow children, and decode descriptors. This is the default invocation:

   ```bash
   strace -f -ff -tt -T -yy -s 256 -o trace ./tool --args
   ```

   `-f` matters most: without it threads and children are invisible and the trace seems to stop. `-yy` shows paths and socket endpoints next to descriptor numbers. `-s 256` avoids the 32-character cut in strings. Merge the per-process files by time with `strace-log-merge trace`.

2. Narrow by question:

   | Question | Options |
   |---|---|
   | Which files does it look for? | `-e trace=%file` |
   | What fails? | `-Z` (failed calls only) |
   | Who touches this path? | `-P /etc/app.conf` |
   | Network activity | `-e trace=%network` |
   | What does it start? | `-f -e trace=%process -s 4096 -v` |
   | From where in the code? | `-k` (stack trace; the build must support it) |

3. **Read from the end** for failures. Find the error message's `write`, then look upwards for the last failed call that matters. Most `ENOENT` lines are normal search-path probing. A single `EACCES`, `ECONNREFUSED` or `EINVAL` shortly before the message is the lead.
4. **For hangs** attach to the process: `strace -f -p PID`. An unfinished `futex(...` is a lock wait, `read(7<pipe:[...]>` or `recvfrom` names the peer, `wait4` means a child, and no output at all means it is looping in user space: use a profiler.
5. **For slowness**, `strace -c -w -f` summarises **wall time** per call. Without `-w` the summary is CPU time in the kernel, so a five-second blocking `connect` appears as almost nothing. In a full trace sort by the `-T` value in angle brackets.

## Fault injection

Test error paths without a full disk or a broken network:

```bash
strace -f -e inject=fsync:error=EIO:when=3 ./app
strace -f -e inject=openat:error=EMFILE:when=20+ ./app
strace -f -e inject=connect:delay_enter=2000000 ./app
```

`when=3` hits only the third call, `20+` every call from the 20th. Counting is per traced thread. The delay is in microseconds. The call is not executed when an error is injected, so state stays consistent with a real failure.

## Limits

- Every traced call costs several context switches. Programs that make many calls can slow by one or two orders of magnitude, enough to trigger timeouts. `--seccomp-bpf` together with `-f` avoids stops for calls you did not select, but works only when strace starts the program, not with `-p`.
- On a busy production process prefer `perf trace -p PID` or a BPF tool.
- Not visible: `clock_gettime` and other vDSO calls, reads and writes through `mmap`, and I/O done by io_uring.
- Setuid programs lose their privilege when traced by a normal user, so they fail for a new reason. Run strace as root with `-u USER`.
- `Operation not permitted` on attach: Yama's `ptrace_scope`, a missing `SYS_PTRACE` capability in the container, or another tracer already attached.

## Pitfalls

- Traces contain passwords, tokens and file contents. Review them before attaching to a ticket.
- `EAGAIN` and `EINPROGRESS` on non-blocking sockets, and `ERESTARTSYS`, are not errors.
- `<unfinished ...>` and `<... resumed>` lines belong together. `-ff` with separate files avoids that interleaving.
- Filtering on `open` misses modern libc, which calls `openat`; `stat` may be `newfstatat` or `statx`. Use the `%file` class.

## Verify

- Change only the suspected input (create the file, fix the permission, open the port) and rerun; both the failed call and the symptom disappear.
- After a fix for wrong path lookup, `-e trace=%file` shows the intended file being opened first.
- For injected faults, the program reports the error, leaves no partial output, and exits with a failure status.

## References

- [strace(1)](https://man7.org/linux/man-pages/man1/strace.1.html)
- [syscalls(2)](https://man7.org/linux/man-pages/man2/syscalls.2.html)
- [ptrace(2): Yama restrictions](https://man7.org/linux/man-pages/man2/ptrace.2.html)
