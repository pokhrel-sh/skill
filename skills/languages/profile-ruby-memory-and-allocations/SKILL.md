---
name: profile-ruby-memory-and-allocations
description: Work out why a Ruby or Rails process grows, by separating retained objects from malloc fragmentation and allocation churn, then fix the cause. Use when Puma or Sidekiq workers bloat, RSS rises after deploy and never falls, GC time is high, heap dumps are needed, or RUBY_GC tuning stopped working after an upgrade. Not for database query tuning.
license: MIT
metadata:
  subcategory: scripting
  technologies: ruby, rails, puma, sidekiq
  stage: optimize
  level: senior
  environment: linux
  tools: objspace, memory_profiler, heapy, jemalloc
  outputs: growth classification, heap dump diff, allocation report
  related: tune-rails-active-record-and-sidekiq, adopt-ruby-ractors-and-fiber-concurrency, profile-heap-growth, diagnose-heap-fragmentation
  version: '1.0'
  provenance: original
---

# Profile Ruby memory and allocations

End state: growth is classified by evidence, one cause is fixed, and RSS under steady load reaches a plateau you can state.

## Decisions

Record `GC.stat` and process RSS every minute for a few hours of steady traffic.

| `heap_live_slots` after major GC | `old_objects` | RSS | Diagnosis |
|---|---|---|---|
| rising | rising | rising | Retained Ruby objects: a real leak. Take heap dumps |
| flat | flat | rising | Fragmentation or native memory: change the allocator first |
| flat | flat | high but flat | One large request set the high-water mark: reduce its peak |

The second row is the most common one for threaded servers. glibc gives threads separate arenas, and long-lived objects pin pages in each of them.

## Workflow

1. **Try the allocator before reading code.** Run one worker with `MALLOC_ARENA_MAX=2`, or preload jemalloc. Confirm that jemalloc is really active; a wrong path in `LD_PRELOAD` prints a warning and is ignored:

   ```bash
   LD_PRELOAD=libjemalloc.so.2 MALLOC_CONF=stats_print:true ruby -e exit 2>&1 | head -n 3
   ```

   If RSS now levels off, stop here.
2. **For a real leak, take three heap dumps** from one process, minutes apart, after warm-up. Without allocation tracing, dumps contain no file or line, so enable it first. Tracing is expensive; use one instance outside the load balancer.

   ```ruby
   require "objspace"
   ObjectSpace.trace_object_allocations_start
   GC.start
   File.open("/tmp/heap-#{Process.pid}-1.json", "w") { |f| ObjectSpace.dump_all(output: f) }
   ```

3. **Keep what is in dumps 2 and 3 but not in 1.** `heapy diff one.json two.json three.json` prints the retained objects by allocation site. Objects only in dump 2 were merely in flight.
4. **Find the owner**, not only the birthplace: search the dump for the leaked address in other objects' `references` until you reach a constant, class variable or thread.
5. **For churn rather than growth**, wrap a single request or job in `MemoryProfiler.report { … }.pretty_print` and read "allocated memory by location". Allocation is GC time, so this is also a CPU optimisation.
6. **Lower the peak**: `find_each` for `all.each`, `pluck` for models you only read, streaming parsers for large files, and `CSV.foreach` for `CSV.read`.
7. **Reduce per-worker cost** with preloading. `Process.warmup` (Ruby 3.3 and later) at the end of boot, before forking, compacts and promotes objects so that children share more pages.

## Pitfalls

- **Ruby 4.1 renamed the tuning variables.** `RUBY_GC_HEAP_INIT_SLOTS` and `RUBY_GC_HEAP_GROWTH_MAX_SLOTS` became `RUBY_GC_HEAP_INIT_BYTES` and `RUBY_GC_HEAP_GROWTH_MAX_BYTES`. The old names are ignored without an error, so an upgrade can undo years of tuning.
- **`ObjectSpace.memsize_of_all` is far below RSS**, because it does not count free slots, fragmentation or most native library memory. A gap is not proof of a leak.
- **Dynamic symbols and methods.** `define_method` or `instance_variable_set` with user-controlled names creates entries that are never collected.
- **Thread-pool leftovers.** `Thread.current[:x]` set in a job survives into the next job on that thread, holding whatever it references.
- **`GC.compact` as a cure for fragmentation.** It moves Ruby slots, not malloc'd buffers, so RSS often stays the same. `GC.auto_compact` is marked experimental in 4.1.
- **A worker killer as the solution.** Recycling is a sound safety net, but set the threshold above the measured plateau, or workers restart constantly and lose their JIT-compiled code.
- **Heap dumps contain string values**, including tokens and personal data.

## Verify

- Replay the same job or request set 1,000 times. `GC.stat[:old_objects]` after `GC.start` differs by a small constant between iterations 500 and 1,000.
- Compare RSS at the same uptime before and after, on the same traffic share, for at least one former growth period.
- Keep an allocation budget in tests for hot paths, for example with the `allocated_objects` count from `memory_profiler`.

## References

- [ObjectSpace: objspace library](https://docs.ruby-lang.org/en/master/ObjectSpace.html)
- [GC.stat](https://docs.ruby-lang.org/en/master/GC.html)
- [Ruby 4.1 NEWS](https://github.com/ruby/ruby/blob/v4.1.0/NEWS.md)
- [memory_profiler](https://github.com/SamSaffron/memory_profiler)
