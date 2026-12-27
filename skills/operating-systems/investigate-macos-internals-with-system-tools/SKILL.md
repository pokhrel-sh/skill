---
name: investigate-macos-internals-with-system-tools
description: Investigate hangs, memory growth, file access, launchd jobs and permission failures on macOS using the built-in command-line tools without disabling System Integrity Protection. Use when an app beachballs, a LaunchAgent will not start, a process cannot read files despite correct modes, or dtruss reports missing privileges. Not for signing problems; see sign-and-notarize-macos-apps.
license: MIT
metadata:
  subcategory: platforms
  technologies: macos, launchd, darwin
  stage: debug
  level: mid
  environment: macos
  tools: sample, footprint, vmmap, fs_usage, log, launchctl, eslogger
  outputs: evidence log, identified cause, minimal reproduction
  related: sign-and-notarize-macos-apps, debug-with-gdb-and-lldb, understand-virtual-memory-and-rss, inspect-elf-macho-and-pe-binaries, diagnose-file-descriptor-exhaustion
  version: '1.0'
  provenance: original
---

# Investigate macOS internals with system tools

End state: the behaviour is explained from tool output on a normally secured Mac, so that the finding also holds on users' machines.

## Decisions

| Question | Start with |
|---|---|
| Why does it hang? | `sample PID 5 -file out.txt`; `sudo spindump PID` adds kernel frames and other processes |
| How much memory does it really use? | `footprint PID` |
| What are the allocations? | `leaks`, `heap`, and `malloc_history` with `MallocStackLogging=1` |
| Which files or calls does it touch? | `sudo fs_usage -w -f filesys PID` |
| Which processes start, and who starts them? | `sudo eslogger exec fork exit` (macOS 13 or newer; the terminal needs Full Disk Access) |
| What did the system say? | `log show --last 10m --predicate '...'` |
| Why does a job not run? | `launchctl print gui/$(id -u)/LABEL` |

## Workflow

1. **Check what the platform allows**: `csrutil status`, and `codesign -d --entitlements - APP`. With SIP on, `dtrace` and `dtruss` cannot inspect system binaries, and `lldb` cannot attach to processes that have the hardened runtime without the `get-task-allow` entitlement. Use your own development build for those.
2. **Hang**: take two samples a few seconds apart. Identical stacks mean blocked; different ones mean busy. In the call graph, the number is how often that frame was seen, and a main thread below `mach_msg` in a run loop is merely idle.
3. **Memory**: use the *physical footprint*, which is what Activity Monitor and the system's kill decisions use. Resident size includes shared clean pages and omits compressed ones. `vmmap -summary PID` splits it by region.
4. **Logs**: narrow by subsystem or process, and add `--info --debug`, because those levels are hidden by default. Debug messages are rarely persisted, so use `log stream` during the reproduction.
5. **launchd**: read `state`, `runs`, `last exit code` and `path` from `launchctl print`. Reload with `bootout` and then `bootstrap`; `load` and `unload` are legacy and hide errors.
6. **Permission denied with correct modes**: suspect TCC privacy control. `log stream --predicate 'subsystem == "com.apple.TCC"'` names the service and the responsible process, which is often the terminal rather than your tool.

## Pitfalls

- **launchd's exit code 78 is `EX_CONFIG`**, usually a bad path, a missing log directory or a wrong owner. `launchctl error 78` decodes it as errno and prints "Function not implemented", which misleads.
- **`log` is also a zsh builtin.** Call `/usr/bin/log`, or you get "too many arguments".
- **System libraries are not on disk.** Most of `/usr/lib` lives in the dyld shared cache, so `ls` fails while linking works. Use `dyld_info` or `otool -L` on the client.
- **launchd jobs have a minimal environment**: a short `PATH`, no shell profile. A job that works in the terminal and not under launchd is normally this.
- **`KeepAlive` with an instantly failing program** is throttled to one start per 10 seconds and looks like a job that sometimes runs.
- **`vmmap`, `heap` and `leaks` suspend the target** while they work. Avoid them on a process the user is depending on.
- **Logs show `<private>`** for dynamic strings unless the developer marked them public; this is not a failure of your filter.
- **Turning SIP off to investigate** changes the system you study. Do it only on a disposable VM.

## Verify

- Reproduce with a small command-line program that makes the same call, and see the same denial or stall.
- Memory: record `footprint` before and after ten repetitions of the action. Growth that repeats is a leak; growth once is a cache.
- After a launchd fix, log out and in, and check that `runs` increases by one with exit code 0 or a running state.
- Confirm on a second Mac or a fresh user account, since TCC grants on your own machine hide missing prompts.

## References

- [launchd jobs: creating daemons and agents](https://developer.apple.com/library/archive/documentation/MacOSX/Conceptual/BPSystemStartup/Chapters/CreatingLaunchdJobs.html)
- [Viewing log messages](https://developer.apple.com/documentation/os/viewing-log-messages)
- [Kernel programming guide: Mach overview](https://developer.apple.com/library/archive/documentation/Darwin/Conceptual/KernelProgramming/Mach/Mach.html)
