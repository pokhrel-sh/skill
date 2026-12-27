---
name: spawn-and-supervise-child-processes
description: Start, monitor, time out and kill child processes from native or scripting code without descriptor leaks, zombies, pipe deadlocks or orphaned grandchildren. Use when a subprocess hangs with full pipes, killing it leaves workers running, a port stays bound after exit, waitpid returns ECHILD, or a supervisor must die together with its children. Not for shell scripts; see write-robust-bash-scripts.
license: MIT
metadata:
  subcategory: processes
  technologies: posix, linux, macos, c, python
  stage: implement
  level: senior
  environment: any
  tools: strace, pstree
  outputs: spawn wrapper, supervision policy, kill tests
  related: handle-unix-signals-correctly, choose-ipc-mechanism, isolate-processes-with-namespaces-and-cgroups, write-robust-bash-scripts, debug-deadlocks-in-native-code
  version: '1.0'
  provenance: original
---

# Spawn and supervise child processes

End state: the child gets only the descriptors you intended, its output can never block it, a timeout ends the *whole tree*, and every exit is reaped and classified.

## Workflow

1. **Use `posix_spawn`** (or your runtime's spawn), not `fork`, from a threaded process. After `fork` only async-signal-safe functions may run in the child before `exec`.
2. **Close by default.** Open everything with `O_CLOEXEC`; setting the flag later with `fcntl` races with a spawn on another thread. For descriptors opened by libraries, also sweep:
   - Linux: `close_range(3, ~0U, CLOSE_RANGE_CLOEXEC)` in the child (5.11), or `posix_spawn_file_actions_addclosefrom_np` (glibc 2.34)
   - macOS: the `POSIX_SPAWN_CLOEXEC_DEFAULT` attribute
3. **Reset signals.** Blocked masks and *ignored* dispositions survive `exec`. A child started with `SIGPIPE` ignored behaves oddly in pipelines. Use `POSIX_SPAWN_SETSIGMASK` and `POSIX_SPAWN_SETSIGDEF`.
4. **Give it its own process group** (`POSIX_SPAWN_SETPGROUP` or `setsid`), so you can signal descendants together with `kill(-pgid, sig)`.
5. **Drain stdout and stderr at the same time**, with poll or threads. Reading one to the end first deadlocks once the other's pipe fills (64 KiB by default on Linux).
6. **Terminate in stages**: `SIGTERM` to the group, a grace period, `SIGKILL` to the group, then `waitpid`. Reap the leader last: once reaped, its id can be reused, and a late `kill` could hit a stranger.
7. **Classify the exit**: `WIFEXITED` with code, or `WIFSIGNALED` with signal. A shell in between turns signal *n* into 128+*n*, so 137 usually means `SIGKILL`, often the OOM killer.

```python
p = subprocess.Popen(cmd, stdout=PIPE, stderr=PIPE, start_new_session=True)
try:
    out, err = p.communicate(timeout=30)
except subprocess.TimeoutExpired:
    os.killpg(p.pid, signal.SIGTERM)
    try:
        out, err = p.communicate(timeout=5)
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, signal.SIGKILL)
        out, err = p.communicate()
```

Descendants that redirected their output do not hold the pipes, so this returns while they still run. If that can happen, end with a check for remaining group members, or contain the job in a cgroup.

## Decisions: waiting for exit

| Situation | Mechanism |
|---|---|
| Linux 5.3+ event loop | `pidfd_open` right after the spawn and before any reaping, then poll it; `pidfd_spawn` from glibc 2.39 |
| macOS, BSD | kqueue `EVFILT_PROC` with `NOTE_EXIT` |
| Older or portable code | `SIGCHLD` handler writing to a pipe, then `waitpid(pid, WNOHANG)` for **each known pid** |
| Descendants may daemonise | cgroup v2: write 1 to `cgroup.kill` (Linux 5.14), or a systemd scope |

## Pitfalls

- **Read blocks after the child is dead**: a grandchild inherited the pipe's write end, so end-of-file never comes. Killing the group fixes it; killing only the direct child does not.
- `waitpid(-1, ...)` in a library steals exit statuses from other code, which then sees `ECHILD`. The same error appears if `SIGCHLD` is set to `SIG_IGN`.
- `PR_SET_PDEATHSIG` fires when the parent **thread** that spawned the child exits, not the process, so a pool thread ending kills healthy children. It also has a race: after setting it, compare `getppid()` with the expected value.
- `PR_SET_CHILD_SUBREAPER` makes orphans reparent to you. You must then reap processes you never started.
- A successful spawn does not mean a successful exec in every libc. Treat exit code 127 as "command not found".
- Restart loops need exponential backoff with jitter and a reset after a healthy period, or one bad config produces a fork storm.

## Verify

- Test child: starts a grandchild, ignores `SIGTERM`, writes 1 MiB to stderr first. The wrapper returns on time and `pgrep -g PGID` finds nothing.
- `ls -l /proc/PID/fd` for the child shows 0, 1, 2 and nothing unexpected.
- After 10,000 spawns there are no `Z` entries in `ps`, and the parent's descriptor count is unchanged.
- `kill -9` the supervisor and check that what happens to the children is what you documented.

## References

- [posix_spawn(3)](https://man7.org/linux/man-pages/man3/posix_spawn.3.html)
- [pidfd_open(2)](https://man7.org/linux/man-pages/man2/pidfd_open.2.html)
- [close_range(2)](https://man7.org/linux/man-pages/man2/close_range.2.html)
- [PR_SET_PDEATHSIG](https://man7.org/linux/man-pages/man2/PR_SET_PDEATHSIG.2const.html)
