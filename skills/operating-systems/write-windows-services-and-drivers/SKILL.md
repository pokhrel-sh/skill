---
name: write-windows-services-and-drivers
description: Build Windows services that start, stop and recover correctly, and decide when a kernel or user-mode driver is needed and how it must be signed and tested. Use when a service fails with error 1053 or 1067, hangs in "Stopping", does not restart after errors, or a driver will not load because of its signature. Not for crash analysis; see debug-windows-with-windbg.
license: MIT
metadata:
  subcategory: platforms
  technologies: windows, win32, wdf, c, c++, csharp
  stage: implement
  level: senior
  environment: windows
  tools: sc, signtool, verifier, inf2cat
  outputs: service host, recovery configuration, driver decision, signing plan
  related: debug-windows-with-windbg, analyze-windows-performance-with-etw, sign-windows-binaries-and-build-msix, prevent-privilege-escalation-paths, spawn-and-supervise-child-processes
  version: '1.0'
  provenance: original
---

# Write Windows services and drivers

End state: the service control manager always knows the true state, failures lead to a restart, and kernel code exists only where nothing else works.

## Decisions

| Need | Choose |
|---|---|
| Background work, no hardware | Service with the least privileged account |
| Work that starts and ends, or runs per user | Scheduled task, not a service |
| USB device with a simple protocol | WinUSB with the inbox driver; no driver of your own |
| Device logic without direct memory access or interrupts at high IRQL | UMDF 2: a crash ends a process, not the machine |
| Interrupts, DMA, file system or network filtering | KMDF, or the matching mini-filter or WFP model |

## Workflow

### Service

1. **Call `StartServiceCtrlDispatcher` within 30 seconds** of process start, before any initialisation. Late calls give error 1053. Slow .NET start-up and certificate revocation checks on machines without internet access are typical reasons.
2. **In `ServiceMain`, report `SERVICE_START_PENDING`**, raise the checkpoint within each `dwWaitHint` period, and report `RUNNING` only when requests can be served.
3. **Return quickly from the control handler.** It has 30 seconds. Report `STOP_PENDING`, signal the worker, and return.
4. **Plan for shutdown.** The preshutdown default is only 10 seconds since Windows 10 build 15063; it was three minutes. Raise it explicitly with `ChangeServiceConfig2` when a flush needs longer.
5. **Configure recovery, including errors**:

   ```text
   sc failure MySvc reset= 86400 actions= restart/5000/restart/30000/restart/60000
   sc failureflag MySvc 1
   ```

   By default, recovery runs only when the process dies *without* reporting `STOPPED`. A service that catches its exception and stops politely with an error code stays down unless the flag is set. The documentation says the flag takes effect at the next system start.
6. **Pick the account**: a virtual account `NT SERVICE\MySvc`, or a gMSA for domain resources. Avoid LocalSystem.

### Driver

1. Start from the WDK's KMDF template, and test on a VM or second machine attached to a kernel debugger. Never on your workstation.
2. Annotate with SAL and run Static Driver Verifier or CodeQL's driver queries; both are part of the certification path.
3. **Plan signing early.** Release drivers must be signed through Partner Center, which needs an EV certificate. HLK-tested submission is the route for retail. Attestation signing skips the HLK, and Microsoft documents it as being for testing scenarios, without retail publication on Windows Update.
4. Build for memory integrity (HVCI): no writable and executable memory, and non-executable pool.

## Pitfalls

- **Unquoted paths with spaces** in the service's `ImagePath` allow privilege escalation. Quote them, and make the directory writable only by administrators.
- **`sc` syntax needs a space after `=`** and none before; otherwise it prints help and changes nothing.
- **Session 0 has no desktop.** A message box from a service hangs invisibly. Use a per-user companion process and an authenticated named pipe.
- **The working directory is `System32`.** Relative paths fail only when run as a service.
- **Touching pageable memory at `DISPATCH_LEVEL`** works until the page is trimmed. Driver Verifier forces it to show.

## Verify

- `sc queryex MySvc` during start, stop and a forced failure shows the expected state and exit code. Kill the process, and also make it stop with an error; it returns both times.
- Reboot with work in flight and confirm nothing is lost.
- Run the installer, upgrade and removal on a clean VM; no service entry or file is left.
- Drivers: standard Driver Verifier settings on your driver only, plus the HLK device tests, with sleep, hibernate and surprise removal during I/O, and memory integrity on.

## References

- [Service control handler function](https://learn.microsoft.com/en-us/windows/win32/services/service-control-handler-function)
- [SERVICE_FAILURE_ACTIONS_FLAG](https://learn.microsoft.com/en-us/windows/win32/api/winsvc/ns-winsvc-service_failure_actions_flag)
- [Driver signing offerings](https://learn.microsoft.com/en-us/windows-hardware/drivers/dashboard/driver-signing-offerings)
- [Driver Verifier](https://learn.microsoft.com/en-us/windows-hardware/drivers/devtest/driver-verifier)
