---
name: analyze-windows-performance-with-etw
description: Record and interpret Event Tracing for Windows data with WPR and Windows Performance Analyzer to explain CPU use, waits, disk stalls and slow startup. Use when a Windows app is slow with an idle CPU, the UI freezes, boot or logon takes long, or DPC time is high. Not for crash dumps; see debug-windows-with-windbg.
license: MIT
metadata:
  subcategory: platforms
  technologies: windows, etw, wpa
  stage: optimize
  level: senior
  environment: windows
  tools: wpr, wpa, xperf, logman
  outputs: etl trace, wait chain explanation, recording profile, before and after traces
  related: debug-windows-with-windbg, diagnose-latency-spikes, design-trustworthy-benchmarks, detect-performance-regressions-in-ci, diagnose-dotnet-production-with-dotnet-tools
  version: '1.0'
  provenance: original
---

# Analyze Windows performance with ETW

End state: the slow interval is explained by a named thread that was running, ready or waiting, and by whoever kept it so.

## Workflow

1. **Record the shortest useful trace** from an elevated prompt:

   ```text
   wpr -start GeneralProfile -start CPU -start DiskIO -start FileIO -filemode
   ... reproduce the problem once ...
   wpr -stop C:\traces\freeze.etl "UI freeze when opening a project"
   ```

   Without `-filemode`, WPR records to a circular memory buffer: ideal for rare events, because you stop right after one, and wrong for long scenarios, because the start is overwritten.
2. **Mark the interval.** `wpr -marker "click"`, or your own events. Reading a trace without a known start and end wastes most of the time spent.
3. **Load symbols** in WPA under Trace, Configure Symbol Paths, then Load Symbols. Restrict it to your modules plus `ntdll` and `kernelbase`, since loading everything can take an hour.
4. **Zoom to the interval and pick the graph.**

   | What the thread did | Graph |
   |---|---|
   | Ran | CPU Usage (Sampled), grouped by stack |
   | Waited, or was ready but not scheduled | CPU Usage (Precise) |
   | Waited for a disk | Disk Usage, then File I/O for the path |
   | Interrupted by drivers | DPC/ISR Duration |

5. **Follow the wait chain** in CPU Usage (Precise). For your thread's longest `Waits (us)`, read `New Thread Stack` for what it waited in, and `Readying Process`, `Readying Thread Id` and `Ready Thread Stack` for who woke it. Repeat with that thread until you find one that was running or blocked on I/O.
6. **Add your own events** with TraceLogging. Start/stop pairs appear as regions, so future traces explain themselves.

## Decisions

- **Sampled shows running code only**, one sample per millisecond by default. It says nothing about a frozen window that sits idle. Begin with Precise whenever CPU use is low.
- **`Ready (us)` large**: not enough CPU, or lower priority. **`Waits (us)` large**: a dependency. They need opposite fixes.
- **Heap growth**: turn on heap tracing for one executable with `wpr -heaptracingconfig APP.exe enable`, record the `Heap` profile, and disable it afterwards.
- **Boot and logon**: `wpr -boottrace -addboot GeneralProfile -filemode`, reboot, then `wpr -boottrace -stopboot FILE.etl`.

## Pitfalls

- **"Events were lost"** makes stacks and waits wrong without any other sign. Check the trace properties, use a faster disk or a lighter profile (`CPU.light`), and record again.
- **The verbose variant is the default** when a profile name has no suffix, and it increases both size and overhead.
- **File mode is unbounded** and fills the disk on a forgotten recording. `wpr -status` shows an active one, and `wpr -cancel` discards it.
- **Antivirus filters are billed to your process.** File opens that take milliseconds often have the filter driver on the stack; look for it before rewriting I/O code.
- **Traces expose file names, command lines and user names.** Treat a customer's trace as personal data.
- **A trace taken in a VM** can miss PMU data and reports scheduling as the guest saw it, without host contention.

## Verify

- The parts add up: running, ready and waiting time of the critical thread equals the measured interval.
- Remove the suspected cause on the same machine, record with the same profile, and compare both traces in WPA with an identical time scale.
- Repeat on at least one low-end machine with a cold file cache; a warm cache hides most startup I/O.
- The regression check measures your own ETW event duration, not a stopwatch.

## References

- [WPR command-line options](https://learn.microsoft.com/en-us/windows-hardware/test/wpt/wpr-command-line-options)
- [CPU analysis in WPA](https://learn.microsoft.com/en-us/windows-hardware/test/wpt/cpu-analysis)
- [About event tracing](https://learn.microsoft.com/en-us/windows/win32/etw/about-event-tracing)
