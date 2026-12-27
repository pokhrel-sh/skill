---
name: reduce-dotnet-allocations-with-span
description: Cut garbage on hot .NET paths using Span, ArrayPool and allocation-free parsing or formatting, guided by profiles. Use when gen 0 collections or GC pause time are high, Substring, Split or ToArray dominate an allocation trace, BenchmarkDotNet shows bytes per operation to remove, or CS8352 and CS4007 block a span change. Not for finding leaks; see diagnose-dotnet-production-with-dotnet-tools.
license: MIT
metadata:
  subcategory: dotnet
  technologies: csharp, dotnet
  stage: optimize
  level: senior
  environment: any
  tools: benchmarkdotnet, dotnet-trace, dotnet-counters
  outputs: allocation profile, rewritten hot path, benchmark comparison
  related: diagnose-dotnet-production-with-dotnet-tools, reduce-allocation-rate, avoid-csharp-async-deadlocks, design-trustworthy-benchmarks
  version: '1.0'
  provenance: original
---

# Reduce .NET allocations with Span

End state: the few call sites that create most garbage are rewritten, `Allocated` per operation is lower in a benchmark, and GC time drops in the service.

## Workflow

1. **Check that GC matters.** Watch `dotnet.gc.pause.time` and `dotnet.gc.heap.total_allocated` with `dotnet-counters` on .NET 9+. When pause time is a tiny share of wall time, stop here.
2. **Rank allocation sites** under real load: `dotnet-trace collect -p PID --profile gc-verbose --duration 00:00:00:30`, opened in PerfView or Visual Studio. Fix the top two or three; the rest rarely repays the loss of clarity.
3. **Write a benchmark with `[MemoryDiagnoser]`** for the site using realistic input sizes, and keep the old version as the baseline.
4. **Apply the smallest effective change.**

   | Pattern in the trace | Replacement |
   |---|---|
   | `Substring`, `Split` for parsing | `ReadOnlySpan<char>` slices; `span.Split(',')` enumerates `Range` values (.NET 9) |
   | `int.Parse(s.Substring(..))` | `int.Parse(span)`, or `Utf8Parser` on bytes |
   | Building keys for lookups only | `dictionary.GetAlternateLookup<ReadOnlySpan<char>>()` (.NET 9) |
   | Concatenation and formatting | `string.Create` with a handler, or `destination.TryWrite($"...")` |
   | Temporary `byte[]` in a loop | `stackalloc` for small fixed sizes, otherwise `ArrayPool<byte>.Shared` |
   | LINQ or closures per item | A loop, a `static` lambda with a state argument |
   | Repeated `IndexOfAny` sets | A static `SearchValues<char>` |

5. **Use one buffer pattern for variable sizes.**

   ```csharp
   byte[]? rented = null;
   Span<byte> buf = size <= 256 ? stackalloc byte[256] : (rented = ArrayPool<byte>.Shared.Rent(size));
   try { Encode(input, buf[..size]); }
   finally { if (rented is not null) ArrayPool<byte>.Shared.Return(rented); }
   ```

## Pitfalls

- **`Rent(n)` returns at least `n` elements**, often more, with old contents. Slice to the requested size. Code using `.Length` sends another request's data.
- **Returning an array twice, or using it after return,** corrupts unrelated requests much later. Never store a rented array in an object without a single disposer. Use `clearArray: true` for secrets.
- **`stackalloc` in a loop** releases memory only when the method exits, so it overflows the stack. Allocate once above the loop, and cap any size derived from input.
- **Spans cannot live across `await`.** C# 13 allows span locals in async methods between awaits only; use `Memory<T>` for the crossing part.
- **C# 14 converts arrays to spans implicitly.** `array.Contains(x)` in an expression tree then binds to `MemoryExtensions` and can fail at run time in interpreted expressions. Call `Enumerable.Contains` explicitly there.
- **`params ReadOnlySpan<T>` overloads** (C# 13) remove some array allocations simply by recompiling. Measure after the framework upgrade before rewriting.
- **Arrays of 85,000 bytes and larger go to the large object heap** and are collected with gen 2. A pooled buffer just above that size is worth more than many small savings.
- **A struct cast to an interface or captured by a lambda is boxed**, cancelling the benefit. The trace shows it under the struct's own name.

## Verify

- BenchmarkDotNet reports a lower `Allocated` column, and `Mean` is no worse, for small, typical and maximum input.
- Property or fuzz tests compare the new parser with the old for equal output, including empty input, trailing separators and multi-byte characters split across buffers.
- `dotnet-counters` in a load test shows a lower allocation rate at the same request rate, with p99 improved or unchanged.

## References

- [Memory and span usage guidelines](https://learn.microsoft.com/en-us/dotnet/standard/memory-and-spans/memory-t-usage-guidelines)
- [ArrayPool](https://learn.microsoft.com/en-us/dotnet/api/system.buffers.arraypool-1)
- [C# 14 span overload resolution change](https://learn.microsoft.com/en-us/dotnet/core/compatibility/core-libraries/10.0/csharp-overload-resolution)
- [BenchmarkDotNet diagnosers](https://benchmarkdotnet.org/articles/configs/diagnosers.html)
