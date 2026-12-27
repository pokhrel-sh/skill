---
name: run-desktop-background-agents
description: Run a per-user or system helper that survives logout, sleep, updates and user opt-out on macOS, Windows and Linux. Use when a login item does not start, a launchd job is throttled or restarts in a loop, a scheduled task dies on battery or after three days, a Windows service cannot show UI, or an agent keeps running an old version after an update.
license: MIT
metadata:
  subcategory: integration
  technologies: launchd, windows task scheduler, windows services, systemd
  stage: implement
  level: senior
  environment: windows, macos, linux
  tools: launchctl, schtasks, systemctl
  outputs: agent registration, lifecycle handling, update and uninstall path
  related: design-desktop-ipc-protocols, build-tray-and-menu-bar-apps, write-windows-services-and-drivers, coordinate-graceful-shutdown, implement-desktop-auto-updates
  version: '1.0'
  provenance: original
---

# Run desktop background agents

End state: one agent per user session (or one per machine), started by the operating system, visible to and controllable by the user, replaced cleanly on update and removed on uninstall.

## Decisions

| Requirement | macOS | Windows | Linux |
|---|---|---|---|
| Runs in the user's session, may show UI | LaunchAgent through `SMAppService.agent` | Run key or logon-triggered task | systemd user unit bound to `graphical-session.target` |
| Runs without anyone logged in | LaunchDaemon through `SMAppService.daemon`, needs admin approval | Windows service | systemd system unit |
| Periodic work only | `StartCalendarInterval` in the agent | Scheduled task | User timer with `Persistent=true` |

Prefer periodic over resident. A process that wakes for ten seconds each hour needs no memory-leak or sleep handling.

## Workflow

1. **Register through the current API.** On macOS 13 and later use `SMAppService` with the property list inside the app bundle at `Contents/Library/LaunchAgents`. Check `status`: `.requiresApproval` means the user has switched it off in System Settings. Explain and open that pane; do not re-register in a loop.
2. **Set restart policy with a brake.** launchd waits 10 seconds between launches by default (`ThrottleInterval`), so a crash loop looks like a job that "sometimes" runs. Use `KeepAlive` with `SuccessfulExit` set to false so a deliberate exit stays stopped. In systemd pair `Restart=on-failure` with `StartLimitBurst`.
3. **Undo Task Scheduler defaults.** Tasks created through the API refuse to start on battery, stop when the machine switches to battery, end after 72 hours, and run at below-normal priority. Set `DisallowStartIfOnBatteries`, `StopIfGoingOnBatteries`, `ExecutionTimeLimit` (`PT0S` for none) and `Priority` explicitly.
4. **Assume a bare environment.** launchd and services do not read shell profiles: `PATH` is minimal, the working directory is `/` or `System32`, and mapped drives do not exist. Use absolute paths and pass configuration through files.
5. **Enforce a single instance** with a lock that the kernel releases on death (`flock`, a named mutex), not a PID file.
6. **Handle sleep and network changes.** After resume, timers may fire together and sockets may be dead without an error. Subscribe to power notifications, add jitter, reconnect.
7. **Plan the update**: ask the agent to drain, stop it through its service manager, replace the binary, start it. Killing it directly makes the manager relaunch the old binary while you are copying.

## Pitfalls

- **Services cannot show windows.** They live in session 0, isolated from the desktop since Windows Vista. Pair the service with a per-session companion and talk over IPC.
- **systemd user units stop at the last logout** unless `loginctl enable-linger` is set, and enabling it is a policy choice for the machine's owner.
- **Moving or translocating the macOS app** invalidates the registration, because the agent lives in the bundle. Register only after the app runs from `/Applications`.
- **Fast user switching** creates several sessions; endpoints, locks and ports need a user or session suffix.
- **Silent autostart** erodes trust and appears in the system's startup list anyway. Ask first, and honour a user's disable even after reinstalling.

## Verify

- Reboot, log in, and list state with `launchctl print gui/$UID/LABEL`, `schtasks /query /v` or `systemctl --user status UNIT`.
- Kill the agent: it returns once, after the throttle. Ask it to quit: it stays stopped.
- Unplug a laptop for an hour, sleep it overnight, then check the agent's own log for gaps and duplicate runs.
- Update across two versions while the agent works. The reported version changes and no temporary files remain.
- Uninstall and confirm that no login item, task or unit is left.

## References

- [SMAppService](https://developer.apple.com/documentation/servicemanagement/smappservice)
- [Task Scheduler task settings](https://learn.microsoft.com/en-us/windows/win32/taskschd/tasksettings)
- [systemd.service](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html)
- [Creating launchd jobs](https://developer.apple.com/library/archive/documentation/MacOSX/Conceptual/BPSystemStartup/Chapters/CreatingLaunchdJobs.html)
