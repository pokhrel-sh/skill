---
name: diagnose-node-event-loop-blocking
description: Prove whether a slow Node.js service is blocking its event loop, starving the libuv thread pool or just waiting, then find the exact synchronous code. Use when all requests stall together, p99 spikes while CPU is one full core, health checks time out under load, timers fire late, or dns.lookup and fs calls queue. Not for memory growth.
license: MIT
metadata:
  subcategory: javascript
  technologies: nodejs, javascript, typescript
  stage: debug
  level: mid
  environment: linux
  tools: node, perf_hooks, chrome devtools
  outputs: event loop delay metric, CPU profile, offloading or chunking change
  related: find-nodejs-memory-leaks, harden-express-and-fastify-services, process-large-files-in-streams, profile-cpu-with-flame-graphs
  version: '1.0'
  provenance: original
---

# Diagnose Node event loop blocking

End state: loop delay is a monitored metric, the blocking call is identified by a profile, and worst-case delay under load stays within a budget you chose.

## Decisions

Take two numbers before opening a profiler: event loop delay (`monitorEventLoopDelay`) and event loop utilisation (ELU).

| Delay | ELU | Meaning |
|---|---|---|
| High max, moderate ELU | below about 0.7 | A few long synchronous tasks |
| High everywhere | near 1 | CPU saturation; more processes or less work |
| Low | low, but latency is high | Waiting on a dependency or on the thread pool |

The third row is the trap. `fs.*`, `dns.lookup`, `zlib`, and async `crypto` such as `pbkdf2` and `scrypt` share a libuv pool of only four threads by default. Four slow lookups stall every file read while the loop looks idle.

## Workflow

1. **Export the metric** and reset it per scrape, or one start-up spike hides everything after it. Values are nanoseconds.

   ```js
   const { monitorEventLoopDelay, performance } = require('node:perf_hooks');
   const h = monitorEventLoopDelay({ resolution: 10 });
   h.enable();
   let last = performance.eventLoopUtilization();
   setInterval(() => {
     const now = performance.eventLoopUtilization();
     const elu = performance.eventLoopUtilization(now, last).utilization;
     report({ p99ms: h.percentile(99) / 1e6, maxms: h.max / 1e6, elu });
     h.reset();
     last = now;
   }, 10_000).unref();
   ```

   An idle process reads roughly the resolution (about 10 ms here), not zero. Alert on the excess.
2. **Capture a CPU profile under realistic load.** Start with `node --cpu-prof --cpu-prof-dir=/tmp/prof server.js`, drive traffic, stop, and open the `.cpuprofile` in Chrome DevTools. For a running process, send `SIGUSR1` to open the inspector on localhost and tunnel to it.
3. **Read the timeline, not only the totals.** You want one wide block. A function with a large total made of thousands of tiny calls is not what stalls the others.
4. **Suspect these first**: `JSON.parse` or `JSON.stringify` on multi-megabyte bodies, regular expressions with nested quantifiers on user input, `*Sync` functions on the request path, sorting or mapping entire result sets, server-side rendering of large pages, and synchronous log transports. `--trace-sync-io` prints a stack for synchronous I/O after the first loop turn.
5. **Fix in this order**: do less (paginate, select fewer fields, cap the body size), stream it, split it, then move it to a worker.
   - Split with `setImmediate` between chunks of a few milliseconds.
   - Use a pool of worker threads, not one per request. Start-up and structured cloning can cost more than a short task, so transfer `ArrayBuffer`s.
6. **For pool starvation**, set `UV_THREADPOOL_SIZE` in the environment before Node starts. Assigning `process.env` after the pool has been used does nothing.

## Pitfalls

- **`await` does not yield to I/O.** Awaiting an already resolved promise continues in the microtask queue, which drains completely before timers and sockets. An async loop over a million cached items blocks exactly like a synchronous one.
- **An `async` function is not a background task.** Its body runs synchronously until the first real suspension.
- **Per-request latency blames the victims.** Slow traces show every endpoint that happened to be queued. Correlate by time with loop delay instead.
- **Long garbage collections look like blocking.** Check for `(garbage collector)` in the profile, or run with `--trace-gc`, before rewriting code.
- **Raising the replica count** hides the symptom: each replica still freezes whoever shares it with the heavy request.
- **`clinic` and similar wrappers** have had no stable npm release since 2023. Prefer the built-in flags on current Node versions.

## Verify

- Load the cheap endpoint while calling the heavy one repeatedly. Its p99 should barely change.
- Maximum loop delay across a full load run stays below the budget (start at 50 to 100 ms for an interactive API).
- Add a regression test that runs the fixed function on worst-case input and asserts the measured delay.

## References

- [Don't block the event loop](https://nodejs.org/en/learn/asynchronous-work/dont-block-the-event-loop)
- [perf_hooks.monitorEventLoopDelay](https://nodejs.org/api/perf_hooks.html#perf_hooksmonitoreventloopdelayoptions)
- [UV_THREADPOOL_SIZE](https://nodejs.org/api/cli.html#uv_threadpool_sizesize)
