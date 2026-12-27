---
name: handle-unix-signals-correctly
description: Handle SIGTERM, SIGINT, SIGCHLD, SIGPIPE and fault signals in native services using safe handlers, signalfd or a dedicated thread. Use when graceful shutdown hangs or is skipped, a container ignores docker stop, a handler deadlocks in malloc or printf, calls fail with EINTR, or a write to a closed socket kills the process. Not for orchestrating child exits; see spawn-and-supervise-child-processes.
license: MIT
metadata:
  subcategory: processes
  technologies: posix, linux, macos, c, c++
  stage: implement
  level: senior
  environment: any
  tools: strace, kill
  outputs: signal handling design, shutdown test
  related: spawn-and-supervise-child-processes, build-event-loops-with-epoll-and-kqueue, debug-deadlocks-in-native-code, debug-native-crashes-from-core-dumps, harden-container-runtime
  version: '1.0'
  provenance: original
---

# Handle Unix signals correctly

End state: ordinary code, not a signal handler, performs the shutdown; no handler calls anything unsafe; and the process exits with a status that tells its parent why.

## Decisions

| Structure of the program | Mechanism |
|---|---|
| Multithreaded, any Unix | Block the signals in `main` before creating threads; one thread loops on `sigwait` |
| Linux event loop | Block, then read a `signalfd` in the loop |
| macOS or BSD event loop | `EVFILT_SIGNAL`, with the disposition set to `SIG_IGN` |
| Single-threaded or library code | Handler that writes one byte to a non-blocking pipe |
| Crash reporting (`SIGSEGV`, `SIGABRT`) | A real handler on an alternate stack |

## Workflow

1. Block first, then create threads. Threads inherit the mask; a thread that some library started before the block can still receive the signal and run the default action.

   ```cpp
   sigset_t set;
   sigemptyset(&set);
   sigaddset(&set, SIGTERM);
   sigaddset(&set, SIGINT);
   pthread_sigmask(SIG_BLOCK, &set, nullptr);
   std::thread([set] {
     int sig;
     sigwait(&set, &sig);
     request_shutdown(sig);          // normal code: locks and logging are fine
     sigwait(&set, &sig);            // second Ctrl-C: give up
     _exit(128 + sig);
   }).detach();
   ```

2. If you do write a handler, limit it to: saving and restoring `errno`, setting a `volatile sig_atomic_t` or lock-free atomic, and calling functions listed in signal-safety(7). `printf`, `malloc`, `syslog`, `exit` and C++ `throw` are not on the list.
3. Install with `sigaction`, not `signal`, and choose `SA_RESTART` on purpose. Even with it, `epoll_wait`, `poll`, `select`, `nanosleep` and sockets with a timeout set always return `EINTR`.
4. Ignore `SIGPIPE` for the process, or use `MSG_NOSIGNAL` per send on Linux (`SO_NOSIGPIPE` on macOS), and handle `EPIPE`. A library should use the per-call form and leave process state alone.
5. Undo it in children: ignored and blocked signals survive `exec`.
6. When terminated by a signal, clean up, restore `SIG_DFL`, unblock, and `raise` it again. The parent then sees a real signal death. Exiting 0 on `SIGINT` makes a shell loop carry on after Ctrl-C.

## Containers

PID 1 gets no default action for signals it has not handled, so `SIGTERM` is **ignored** and the runtime sends `SIGKILL` after the grace period (10 s in Docker, 30 s in Kubernetes). Install a handler, or run under `docker run --init`. A shell-form `CMD` makes `sh` PID 1, and it does not forward signals; use the exec form.

## Pitfalls

- Signals are not queued: ten `SIGCHLD` may arrive as one. Loop with `WNOHANG` until nothing is left.
- `signalfd` without blocking the signal does nothing useful, because the default action still happens.
- The disposition is per process, the mask is per thread, and the signal goes to *any* thread that does not block it. "It works in the main thread" is luck.
- A stack-overflow `SIGSEGV` handler needs `sigaltstack` in **each thread** plus `SA_ONSTACK`, or the handler faults too.
- Returning from a `SIGSEGV` handler re-executes the faulting instruction forever. Re-raise with the default action, so a core dump is still produced.
- `SIGKILL` and `SIGSTOP` cannot be handled, so durability must not depend on the shutdown path.
- Go, the JVM and Python install their own handlers. Native libraries loaded there must chain, not replace.

## Verify

- Send `SIGTERM` in a loop at random points of the startup and load phases: `for i in $(seq 200); do ./srv & sleep 0.0$RANDOM; kill -TERM $!; wait $!; done`. There must be no hang and no unexpected status.
- `grep -E 'Sig(Blk|Ign|Cgt)' /proc/PID/status` matches the design for every thread under `/proc/PID/task/`.
- `docker stop` returns well inside the grace period, with exit code 143 or your documented code.
- Interrupt a client in mid-response; the server survives the broken pipe.

## References

- [signal(7)](https://man7.org/linux/man-pages/man7/signal.7.html)
- [signal-safety(7)](https://man7.org/linux/man-pages/man7/signal-safety.7.html)
- [signalfd(2)](https://man7.org/linux/man-pages/man2/signalfd.2.html)
