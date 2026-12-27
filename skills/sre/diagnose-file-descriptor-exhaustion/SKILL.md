---
name: diagnose-file-descriptor-exhaustion
description: Resolve "Too many open files" (EMFILE, ENFILE) by finding which descriptors leak, telling a leak from a low limit, and raising limits where they really apply. Use when accept or open fails under load, sockets pile up in CLOSE_WAIT, ulimit changes have no effect on a service, or a file watcher fails with plenty of descriptors free.
license: MIT
metadata:
  subcategory: diagnosis
  technologies: linux, systemd, docker
  stage: debug
  level: mid
  environment: linux
  tools: ss, lsof, prlimit, strace
  outputs: descriptor breakdown, leak fix, correct limits, saturation alert
  related: diagnose-tcp-connection-problems, tune-http-client-connection-pools, trace-syscalls-with-strace, diagnose-unexplained-memory-growth
  version: '1.0'
  provenance: original
---

# Diagnose file descriptor exhaustion

End state: descriptor count is flat under steady load, the limit exceeds measured peak with margin, and an alert fires long before the next exhaustion.

## Workflow

1. **Read the limit of the running process, not of your shell.**

   ```bash
   grep 'open files' "/proc/$PID/limits"
   ls "/proc/$PID/fd" | wc -l
   cat /proc/sys/fs/file-nr   # allocated, unused, system maximum
   ```

   EMFILE is the per-process limit and ENFILE the system-wide one.
2. **Break the descriptors down by type.**

   ```bash
   ls -l "/proc/$PID/fd" | awk '{print $NF}' | sed 's/:.*//' | sort | uniq -c | sort -rn | head -20
   ```

   Mostly `socket` leads to step 3. A repeating path means unclosed files. `pipe` suggests child processes not reaped or closed. Many `anon_inode` entries are epoll, eventfd or inotify instances, commonly a client object created per request.
3. **Group sockets by state and peer.**

   ```bash
   ss -tanp | grep "pid=$PID," | awk '{print $1, $5}' | sort | uniq -c | sort -rn | head -20
   ```

   - `CLOSE-WAIT` growing: the peer closed and *your* code never did. Always a local bug, and no kernel setting expires it.
   - `ESTAB` to one dependency growing: no pool, or a new client per call.
   - `ESTAB` inbound: real load, or missing idle timeouts.
   - `TIME-WAIT` holds no descriptor. If that is what you see, the problem is ephemeral ports instead.
4. **Leak or limit?** Sample the count for an hour. If it follows concurrency and returns, raise the limit. If it steps up with each request or each error, fix the code; a higher limit only delays the crash.
5. **Find the leaking call.** `strace -f -e trace=%desc,%network -p $PID` for a few seconds, matching opens without closes, or a runtime leak detector. Inspect error paths first: response bodies unread on non-200, streams not closed when an exception interrupts.
6. **Relieve a live process without a restart**: `sudo prlimit --pid $PID --nofile=65536:65536`.

## Where limits really come from

| Launched by | Setting |
|---|---|
| systemd unit | `LimitNOFILE=` in the unit. `/etc/security/limits.conf` is applied by PAM at login and does not affect services |
| Docker | `--ulimit nofile=65536:65536`, or daemon defaults |
| Kubernetes | Inherited from the container runtime; no pod field exists |
| Shell | `ulimit -n`, up to the hard limit |

## Pitfalls

- **Same message, different resource.** `inotify_init` returns EMFILE when `fs.inotify.max_user_instances` is reached, so `kubectl logs -f` or a file watcher complains of too many open files with thousands free.
- **CPU at 100% as the first symptom.** A server whose `accept` fails with EMFILE stays readable in epoll and spins.
- **`select()` breaks above descriptor 1023** regardless of the limit, corrupting memory in C programs. Raising limits can expose it.
- **Unlimited is harmful as well.** Some older programs loop over every possible descriptor to close them at start, which takes minutes with a limit of a billion.
- **Failure cannot be logged.** Opening a log file or resolving DNS needs a descriptor too, so expect unrelated errors.

## Verify

- Under steady load for several hours the count varies around a constant; after load stops it returns to the idle baseline.
- Force the error path (dependency returns 500, client disconnects) 1,000 times; the count is unchanged.
- Restart via the service manager and recheck `/proc/$PID/limits`.
- Alert at `process_open_fds / process_max_fds > 0.7`.

## References

- [getrlimit(2): RLIMIT_NOFILE](https://man7.org/linux/man-pages/man2/getrlimit.2.html)
- [systemd.exec: process limits](https://man7.org/linux/man-pages/man5/systemd.exec.5.html)
- [prlimit(1)](https://man7.org/linux/man-pages/man1/prlimit.1.html)
