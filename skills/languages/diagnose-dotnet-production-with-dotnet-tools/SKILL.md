---
name: diagnose-dotnet-production-with-dotnet-tools
description: Investigate a live .NET process with dotnet-counters, dotnet-trace, dotnet-gcdump and dotnet-dump, including inside containers. Use when a .NET service shows high CPU, growing memory, hangs or crashes in production, the tools cannot find or attach to the process, or a dump must be captured on crash. Not for fixing blocked async code; see avoid-csharp-async-deadlocks.
license: MIT
metadata:
  subcategory: dotnet
  technologies: dotnet, csharp, docker, kubernetes
  stage: debug
  level: mid
  environment: linux
  tools: dotnet-counters, dotnet-trace, dotnet-gcdump, dotnet-dump, dotnet-monitor
  outputs: captured evidence, root cause, reusable capture procedure
  related: avoid-csharp-async-deadlocks, reduce-dotnet-allocations-with-span, diagnose-high-cpu-in-production, diagnose-unexplained-memory-growth, debug-crashing-containers
  version: '1.0'
  provenance: original
---

# Diagnose .NET in production with dotnet tools

End state: the cheapest tool that answers the question was used, artifacts are saved off the host, and the same capture works next time without improvising.

## Choose by question

| Question | Tool | Cost to the process |
|---|---|---|
| Which resource is abnormal? | `dotnet-counters monitor -p PID` | Negligible |
| Where are threads right now? | `dotnet-stack report -p PID` | Brief |
| Where does time go? | `dotnet-trace collect -p PID --duration 00:00:00:30` | Low to moderate |
| Which types fill the heap? | `dotnet-gcdump collect -p PID` | Induces a full gen 2 GC; pauses |
| Who holds this object, what is this lock? | `dotnet-dump collect -p PID` | Process frozen while written; file as large as memory |

Take counters first, always. They tell whether the managed heap explains the resident memory; when it does not, a gcdump is wasted time.

## Workflow

1. **Attach in a container.** Tools talk over a Unix socket in `$TMPDIR`, so they need the same user and the same `/tmp` as the target. In Kubernetes use a sidecar or ephemeral container that shares the process namespace and the `/tmp` volume. Single-file tool downloads avoid installing an SDK.
2. **High CPU**: on Linux with kernel 6.4+, .NET 10+ and root, use `dotnet-trace collect-linux -p PID`, which samples actual CPU and includes native frames. The portable `collect` samples *wall-clock* time of all threads, so sleeping threads look hot; read it for blocking, not for CPU.
3. **Memory growth**: take two gcdumps about 30 minutes apart, compare counts by type, then use a full dump for the roots.

   ```bash
   dotnet-dump collect -p "$PID" --type Heap -o /dumps/app.dmp
   dotnet-dump analyze /dumps/app.dmp -c "dumpheap -stat" -c "exit"
   ```

   In the shell, `dumpheap -mt MT` lists instances and `gcroot ADDRESS` prints the holding chain.
4. **Hang**: `clrthreads`, `syncblk` for owned monitors, and `dumpasync --stacks` for tasks that wait without a thread. Only the last one reveals async deadlocks.
5. **Crash**: set `DOTNET_DbgEnableMiniDump=1`, `DOTNET_DbgMiniDumpType=2` (heap) and `DOTNET_DbgMiniDumpName=/dumps/%e.%p.dmp` in the environment beforehand.
6. **Repeated need**: run `dotnet-monitor` as a sidecar with collection rules, so captures trigger on a threshold.

## Pitfalls

- **Dump collection needs `ptrace`.** In Docker add `--cap-add=SYS_PTRACE`; counters and traces work without it.
- **A dump inside a memory-limited container can get it killed**, since pages written to a memory-backed volume count toward the limit. Use a disk volume.
- **`cpu-sampling` no longer exists in `dotnet-trace collect`.** Old runbooks fail; the replacement is `--profile dotnet-common,dotnet-sampled-thread-time`.
- **`DOTNET_EnableDiagnostics=0`** in hardened images disables all attachment. It is read at start-up, so changing it needs a restart.
- **High commit with a small heap** can be Server GC keeping memory for many cores. Check `dotnet.gc.last_collection.memory.committed_size`, then CPU limits and `DOTNET_GCConserveMemory`, before searching for a leak.
- **Opening a Linux dump on another machine** requires matching runtime components. `dotnet-symbol` downloads them; analysing in a container of the same image is simpler.
- **Traces drop events silently** when the buffer is full. Shorten the capture or raise `--buffersize` before trusting counts.
- **Dumps hold connection strings and user data.** Encrypt, restrict, expire.

## Verify

- Rehearse in staging: capture each artifact from the production image and open it successfully.
- The root cause is supported by two independent sources, for example gcdump growth and a `gcroot` chain to the same static field.
- After the fix, the counter that raised the alarm stays flat over more than the original failure interval.

## References

- [.NET diagnostic tools overview](https://learn.microsoft.com/en-us/dotnet/core/diagnostics/tools-overview)
- [Diagnostics in containers](https://learn.microsoft.com/en-us/dotnet/core/diagnostics/diagnostics-in-containers)
- [dotnet-trace](https://learn.microsoft.com/en-us/dotnet/core/diagnostics/dotnet-trace)
- [Collect dumps on crash](https://learn.microsoft.com/en-us/dotnet/core/diagnostics/collect-dumps-crash)
