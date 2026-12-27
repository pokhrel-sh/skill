---
name: find-nodejs-memory-leaks
description: Locate what retains memory in a Node.js process by separating heap, external and native growth, comparing heap snapshots and reading retainer paths. Use when RSS or heapUsed climbs until "JavaScript heap out of memory" or a container OOMKilled, MaxListenersExceededWarning appears, or pods need periodic restarts. Not for leaks in browser pages.
license: MIT
metadata:
  subcategory: javascript
  technologies: nodejs, javascript, typescript, v8
  stage: debug
  level: senior
  environment: linux
  tools: node, chrome devtools
  outputs: memory breakdown, retainer path, leak regression test
  related: find-browser-memory-leaks, diagnose-node-event-loop-blocking, profile-heap-growth, run-soak-tests
  version: '1.0'
  provenance: original
---

# Find Node.js memory leaks

End state: one retainer path explains the growth, the reference is released, and an automated check fails if it returns.

## Discover

Log `process.memoryUsage()` once a minute under steady load. Which field climbs decides the method:

- **`heapUsed`** measured after full collections: JavaScript objects are retained. Continue below.
- **`external` or `arrayBuffers`**: Buffers. Look for a small slice that keeps a large pooled buffer, and for unconsumed streams or HTTP bodies.
- **`rss` only**: native memory. Suspect addons (image, crypto or database drivers) or glibc fragmentation. Test with `jemalloc` through `LD_PRELOAD` before reading any JavaScript.

A sawtooth whose low points are flat is normal garbage collection. Only rising low points are a leak.

Also compare the container limit with V8's limit: `node -p "v8.getHeapStatistics().heap_size_limit / 2**20"`. If the heap limit is near or above the container limit, the kernel kills the process before V8 collects hard, and a healthy service looks leaky. Leave room for buffers and native memory; about 75% of the container limit is a reasonable start for `--max-old-space-size`.

## Workflow

1. **Reproduce with a repeatable loop.** Send the same few hundred requests per round to a single instance.
2. **Take three snapshots**: after warm-up, after round one and after round two. Start the process with a signal handler built in:

   ```bash
   node --heapsnapshot-signal=SIGUSR2 --diagnostic-dir=/tmp/heaps server.js
   kill -USR2 "$PID"
   ```

3. **Compare snapshots 2 and 3** in Chrome DevTools, Memory tab, Comparison view, sorted by "# Delta". Look for a count that is a multiple of the requests in a round. That number identifies the leak faster than bytes do.
4. **Follow the retainers** of one leaked object downwards until you reach something your code owns: a module-level `Map`, an emitter's `_events`, a closure `context`, or a timer list.
5. **Fix the owner.** Bound the cache by entries and by age, remove the listener in the same scope that added it (`{ signal }` or `once`), and clear intervals on disconnect.
6. **Catch the ones you cannot reproduce** with `--heapsnapshot-near-heap-limit=2`, which writes snapshots as the heap approaches its limit. Give it a volume that survives the pod.

## Pitfalls

- **Snapshots are dangerous in production.** Writing one stops the event loop for seconds to minutes and needs roughly as much memory again as the heap. Take the instance out of the load balancer first.
- **Snapshots contain secrets.** Tokens, passwords and customer data are in there as plain strings. Treat the file like a database dump.
- **Closures share one context.** Two functions created in the same scope keep all captured variables alive, so a tiny retained callback can hold a large object that only its sibling used.
- **Raising `--max-old-space-size`** lengthens the interval between crashes and makes collections slower. It is a stopgap while you investigate.
- **Setting `emitter.setMaxListeners(0)`** silences the warning that was pointing at the leak.
- **Labels as cache keys.** Metric clients keep one time series per label combination for ever. A user ID or raw URL in a label is a leak in the metrics registry.
- **Promises that never settle** hold everything in their async frames. Every outbound call needs a timeout.

## Verify

- Repeat the three-snapshot run. The suspect constructor has a delta of about zero.
- Write a regression test with `v8.queryObjects(Session)` (Node 20.13 and later), which runs a full collection and returns the live count. Assert that the count after 1,000 create-and-dispose cycles equals the count before.
- Soak at production request rates for several times the former time-to-crash, watching the low points of `heapUsed`.

## References

- [Using heap snapshots in Node.js](https://nodejs.org/en/learn/diagnostics/memory/using-heap-snapshot)
- [v8.queryObjects and writeHeapSnapshot](https://nodejs.org/api/v8.html)
- [--heapsnapshot-near-heap-limit](https://nodejs.org/api/cli.html#--heapsnapshot-near-heap-limitmax_count)
- [Chrome DevTools: record heap snapshots](https://developer.chrome.com/docs/devtools/memory-problems/heap-snapshots)
