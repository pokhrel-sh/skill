---
name: avoid-csharp-async-deadlocks
description: Remove sync-over-async from C# so requests neither deadlock nor starve the thread pool. Use when .Result, .Wait() or GetAwaiter().GetResult() hangs a WPF, WinForms or classic ASP.NET app, ASP.NET Core latency climbs at low CPU while thread count grows by a few per second, or exceptions from async void crash the process. Not for tracing tools in general; see diagnose-dotnet-production-with-dotnet-tools.
license: MIT
metadata:
  subcategory: dotnet
  technologies: csharp, dotnet, aspnet-core
  stage: debug
  level: mid
  environment: any
  tools: dotnet-counters, dotnet-stack, roslyn analyzers
  outputs: async call chain, analyzer rules, starvation test
  related: diagnose-dotnet-production-with-dotnet-tools, diagnose-python-asyncio-deadlocks, build-aspnet-core-minimal-apis, reduce-dotnet-allocations-with-span
  version: '1.0'
  provenance: original
---

# Avoid C# async deadlocks

End state: no blocking wait on a task in request or UI paths, analyzers prevent new ones, and a burst test shows a stable thread count.

## Identify which failure it is

| | Context deadlock | Thread pool starvation |
|---|---|---|
| Where | WPF, WinForms, MAUI, ASP.NET on .NET Framework, some test runners | ASP.NET Core, workers, any server |
| Mechanism | The blocked thread is the one the continuation needs | Every pool thread blocks; the continuations sit in the queue |
| Symptom | Hangs every time, immediately | Fine when idle, collapses under a burst, recovers slowly |
| `ConfigureAwait(false)` | Helps if used on *every* await below | Changes nothing |

ASP.NET Core has no `SynchronizationContext`. Advice to add `ConfigureAwait(false)` there treats the wrong illness.

## Workflow

1. **Confirm with evidence.** `dotnet-stack report -p PID` prints managed stacks; many threads in `Task.SpinThenBlockingWait` or `ManualResetEventSlim.Wait` below your code locate the call. For starvation, `dotnet-counters monitor -p PID` shows queue length rising together with a slow climb in thread count and low CPU.
2. **Fix from the bottom up.** Replace the blocking I/O call with its async version, make the caller `async Task`, and repeat to the entry point. Stopping halfway moves the block.
3. **Handle places that cannot be async.** Constructors: use a static `CreateAsync` factory. `Dispose`: implement `IAsyncDisposable` and use `await using`. Properties: turn them into methods. `Main` and most framework hooks already support `Task`.
4. **Replace `lock` around awaits** with `SemaphoreSlim(1, 1)` and `await WaitAsync(ct)`, released in `finally`. It is not re-entrant, so a method that calls itself through the lock deadlocks alone.
5. **Library code**: use `ConfigureAwait(false)` on every await, because a UI application may block on you.
6. **Enforce** through `Microsoft.VisualStudio.Threading.Analyzers`: VSTHRD002 (synchronous wait), VSTHRD100 (async void), VSTHRD103 (blocking call where async exists), VSTHRD110 (unobserved task). Raise them to errors in `.editorconfig`.

## Pitfalls

- **Raising `ThreadPool.SetMinThreads`** hides starvation up to the new number. It is a valid stopgap for an incident with a ticket attached, not a repair.
- **`Task.Run(() => FooAsync()).Result`** avoids the context deadlock but uses two threads per call, which accelerates starvation in a server.
- **`async void`** exceptions bypass the caller's `try` and terminate the process. A lambda passed to an `Action` parameter becomes `async void` without any visible sign, for example in `List.ForEach` or `Parallel.ForEach`; use `Parallel.ForEachAsync`.
- **Returning the task without `await` inside `using`** disposes the resource before the work ends.
- **`TaskCompletionSource` runs continuations inline** on the thread that calls `SetResult`, possibly while it holds a lock. Construct it with `TaskCreationOptions.RunContinuationsAsynchronously`.
- **`Lazy<Task<T>>` caches a failure forever.** Reset on fault.
- **Awaiting a `ValueTask` twice**, or reading its `Result` early, is undefined. CA2012 reports it.
- **Synchronous reads hide in serializers and `Stream.Read`** on the request body. ASP.NET Core rejects those by default (`AllowSynchronousIO` is false); enabling the option brings the blocking back.
- **.NET 11 runtime async changes stacks and overhead, not these rules.** Blocking on a task still holds a thread.

## Verify

- Send a burst of several hundred concurrent requests from cold start to an endpoint with 500 ms of downstream delay. p99 stays near 500 ms and the thread count remains almost flat.
- For UI code, call the path from the dispatcher thread in a test with a pumping context, with a timeout.
- The build fails on a newly added `.Result`.

## References

- [Debug thread pool starvation](https://learn.microsoft.com/en-us/dotnet/core/diagnostics/debug-threadpool-starvation)
- [ConfigureAwait FAQ](https://devblogs.microsoft.com/dotnet/configureawait-faq/)
- [Threading analyzers documentation](https://microsoft.github.io/vs-threading/analyzers/index.html)
