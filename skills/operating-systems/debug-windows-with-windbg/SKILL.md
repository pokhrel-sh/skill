---
name: debug-windows-with-windbg
description: Diagnose Windows crashes, hangs, heap corruption and bugchecks with WinDbg, symbols, dump configuration and Time Travel Debugging. Use when an app dies with 0xC0000005 or 0xC0000374, a service hangs, a machine shows a blue screen or MEMORY.DMP, or WinDbg prints wrong symbols. Not for performance traces; see analyze-windows-performance-with-etw.
license: MIT
metadata:
  subcategory: platforms
  technologies: windows, windbg, win32
  stage: debug
  level: senior
  environment: windows
  tools: windbg, cdb, gflags, procdump, ttd
  outputs: dump capture configuration, annotated analysis, root cause
  related: analyze-windows-performance-with-etw, write-windows-services-and-drivers, debug-native-crashes-from-core-dumps, debug-with-gdb-and-lldb, diagnose-dotnet-production-with-dotnet-tools
  version: '1.0'
  provenance: original
---

# Debug Windows with WinDbg

End state: the faulting operation is tied to a source line and to the earlier event that caused it, with a dump setup that catches the next case.

## Workflow

1. **Get a useful dump.** Configure WER per application under `HKLM\SOFTWARE\Microsoft\Windows\Windows Error Reporting\LocalDumps\APP.exe` with `DumpType=2` (full). The default is a mini dump, and only the ten newest are retained. For hangs use `procdump -ma PID`; for a failure without a crash use `procdump -e 1 -f "" PID` to list first-chance exceptions, then filter on the one you want.
2. **Fix symbols before reading any stack.** `.sympath srv*C:\symbols*https://msdl.microsoft.com/download/symbols;C:\build\pdb`, then `.reload /f` and `lm`. A module marked `(export symbols)` or `(no symbols)` makes the frames below it fiction. `!sym noisy` explains a mismatch.
3. **Run `!analyze -v`**, and treat the result as a hint. It blames the first frame outside Microsoft modules.
4. **Switch to the exception context**: `.ecxr` then `k`. Without it you look at the error-reporting code, which explains stacks made of `ntdll` and `KERNELBASE` only.
5. **Follow the class of failure** in the table.
6. **For anything irreproducible by reading, record it** with Time Travel Debugging: `ttd.exe -accepteula -out C:\traces APP.exe`. In the trace, set `ba w8 ADDRESS` and run *backwards* with `g-` to the write that corrupted the value.

## Decisions

| Evidence | Next step |
|---|---|
| `0xC0000005`, address near zero | Null pointer; `dx` the object in the caller |
| `0xC0000005`, executing the address | Call through a freed object; check the vtable with `dps` |
| `0xC0000374` | Heap corruption found *later* than it happened. Re-run with page heap: `gflags /p /enable APP.exe /full` |
| `0xC0000409` | Fail-fast. The subcode in the first parameter matters: 7 is `abort`, 2 is a stack cookie |
| `0xE0434352` | Managed exception; load SOS and use `!pe` |
| No exception, dump of a hung process | `~*k`, `!locks` for critical sections, `!uniqstack` |
| Bugcheck `0xD1`, `0xA`, `0x50` | Driver touching bad memory; enable Driver Verifier for the suspect only |

## Pitfalls

- **A 32-bit process dumped by a 64-bit tool** shows only `wow64` frames. Switch with `!wow64exts.sw`, or use the 32-bit Task Manager from `SysWOW64`.
- **Optimised code reuses registers**, so locals shown in upper frames may be stale. Check with the disassembly or `dv /V`.
- **Discarded PDBs.** The signature must match the exact build. Publish PDBs of every shipped build to a symbol server, with source indexing.
- **Page heap left on** multiplies memory use. Remove it with `gflags /p /disable APP.exe`.
- **Driver Verifier on all drivers can cause a boot loop.** Recover from the recovery console with `verifier /reset`, and take a snapshot first.
- **TTD traces contain all process memory**, including credentials, and they grow quickly. Record the shortest interval possible.

## Verify

- Install a build that crashes on purpose on a clean machine. The dump arrives, and symbols resolve to your source lines.
- The explanation accounts for the exact faulting address and register values, not only for the function.
- After the fix, the original scenario runs under full page heap, or with Driver Verifier for drivers, without a stop.
- The failure bucket disappears from the crash reports in the next release, rather than moving to a neighbouring bucket.

## References

- [Collecting user-mode dumps](https://learn.microsoft.com/en-us/windows/win32/wer/collecting-user-mode-dumps)
- [Time Travel Debugging overview](https://learn.microsoft.com/en-us/windows-hardware/drivers/debuggercmds/time-travel-debugging-overview)
- [!analyze extension](https://learn.microsoft.com/en-us/windows-hardware/drivers/debuggercmds/-analyze)
