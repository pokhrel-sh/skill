---
name: adopt-ruby-ractors-and-fiber-concurrency
description: Choose between threads, fibers with a scheduler, Ractors and processes in Ruby, and adopt the chosen one without breaking libraries. Use when threads give no CPU speedup because of the GVL, thousands of slow HTTP calls need concurrency, Ractor::IsolationError or Ractor::UnsafeError appears, or Ractor#take and Ractor.yield are undefined after upgrading to Ruby 4.
license: MIT
metadata:
  subcategory: scripting
  technologies: ruby, async
  stage: design
  level: senior
  environment: any
  tools: ruby, async gem
  outputs: concurrency model decision, worker implementation, library compatibility check
  related: profile-ruby-memory-and-allocations, tune-rails-active-record-and-sidekiq, choose-python-concurrency-model, pool-postgresql-connections-with-pgbouncer
  version: '1.0'
  provenance: original
---

# Adopt Ruby Ractors and fiber concurrency

End state: the concurrency model matches the workload, and a measurement on your own code shows the gain on the Ruby version you deploy.

## Decisions

| Workload | Use | Limit |
|---|---|---|
| Waiting on many sockets (hundreds or more) | Fibers with a scheduler (`async`) | One blocking C call stops all of them |
| Waiting, moderate count, any library | Threads | GVL, memory per thread |
| Pure-Ruby CPU work, isolated inputs | Ractors, preferably on Ruby 4.1 | Dependencies must be Ractor-safe |
| CPU work using arbitrary gems | Processes | Memory, serialisation |
| CPU work inside a C extension that releases the GVL | Threads already scale | Check the extension |

The Ruby version matters for Ractors. Up to 4.0 a garbage collection stops every Ractor, so allocation-heavy work scales poorly. Ruby 4.1 collects per Ractor.

## Workflow

### Ractors

1. **Test that the dependency loads.** Call the library inside `Ractor.new { … }.value` for your real operation. `Ractor::UnsafeError` means that a C extension has not declared itself safe with `rb_ext_ractor_safe(true)`. If you do not own it, use processes.
2. **Use the 4.x API.** `Ractor.yield` and `Ractor#take` were removed in 4.0. Results come from `#value`, and streams go through a `Ractor::Port`.

   ```ruby
   results = Ractor::Port.new
   workers = Array.new(4) do
     Ractor.new(results) do |out|
       while (path = Ractor.receive)
         out << [path, checksum(path)]
       end
     end
   end
   paths.each_with_index { |p, i| workers[i % workers.size] << p }
   workers.each { |w| w << nil }
   paths.size.times { store(*results.receive) }
   ```

3. **Make shared configuration shareable once**, at boot: `CONFIG = Ractor.make_shareable(load_config)`. It deep-freezes the object, so later mutation anywhere raises `FrozenError`.
4. **Send large buffers with `move: true`.** The default deep-copies. After a move, the sender's variable raises `Ractor::MovedError`.
5. **Size the work item** so that computing takes far longer than copying. Batch small items.
6. **On 4.1, raise `RUBY_GC_RACTOR_HEAP_INIT_BYTES`** for a few long-lived Ractors that allocate a lot. The default of 256 KB per heap makes them collect often.

### Fibers

1. Wrap the entry point in `Async { … }`, and limit concurrency with `Async::Semaphore`. Unbounded fan-out only moves the overload to the remote service.
2. Check every driver. Ruby's own IO, `sleep`, `Queue` and DNS cooperate with the scheduler. A C client that blocks in its own `poll` does not.
3. Size connection pools for fibers, not for threads. In Rails set `config.active_support.isolation_level = :fiber`; otherwise fibers on one thread share a connection and interleave transactions.

## Pitfalls

- **`Thread.current[:key]` is fiber-local.** Under a scheduler each fiber sees `nil`. Use `Fiber[:key]`, which child fibers inherit, or `thread_variable_get` for truly thread-wide data.
- **Constants must hold shareable values.** Reading `LIST = ["a"]` from a non-main Ractor raises `Ractor::IsolationError`, wrapped in a `Ractor::RemoteError` at the caller. Look at `cause`.
- **Monkey patches from a worker.** From 4.1 only the Ractor that created a class may modify it, so libraries that define methods lazily fail outside the main Ractor. Trigger that work at boot.
- **CPU work in a fiber** starves all the others, since switching happens only at a wait. Offload it.
- **Benchmarking with `sleep`** proves that waiting is concurrent, and says nothing about the GVL.

## Verify

- Compare serial, thread, process and Ractor versions on the production data size. Adopt Ractors only if they beat processes by enough to justify the restrictions.
- For fibers, run 1,000 requests against a stub that delays by one second. Total time should be near one second times the number of batches, not the number of requests.
- Run the suite with `-W:experimental` visible and pin the Ruby minor version, because Ractors are still labelled experimental.

## References

- [Ractor](https://docs.ruby-lang.org/en/master/Ractor.html)
- [Ruby 4.0 NEWS: Ractor::Port](https://github.com/ruby/ruby/blob/v4.0.0/NEWS.md)
- [Ruby 4.1 NEWS: per-Ractor GC](https://github.com/ruby/ruby/blob/v4.1.0/NEWS.md)
- [Fiber scheduler interface](https://docs.ruby-lang.org/en/master/Fiber/Scheduler.html)
