---
name: prevent-cache-stampedes
description: Stop expiring or cold cache keys from sending a flood of identical requests to the origin, using request coalescing, soft TTLs and early refresh. Use when database CPU spikes at regular intervals, when latency jumps as a hot key expires, or when flushing or restarting the cache takes the service down. Not for wrong or stale values; see design-cache-invalidation-strategy.
license: MIT
metadata:
  subcategory: capabilities
  technologies: redis, nginx, any
  stage: optimize
  level: senior
  environment: backend service
  tools: redis-cli, load generator
  outputs: coalescing layer, soft ttl policy, cold-start plan, before and after origin load
  related: design-cache-invalidation-strategy, implement-backpressure, prevent-cascading-failures, choose-redis-data-structures
  version: '1.0'
  provenance: original
---

# Prevent cache stampedes

End state: one expiry causes one origin load per key, users are served during the refresh, and an empty cache degrades the service without killing the database.

## Size the problem first

Concurrent duplicate loads are roughly `requests per second for the key x load time in seconds`. A key at 500 rps with a 2 s query puts about 1,000 copies in flight; one at 5 rps with a 20 ms query needs nothing. Count loader executions per key and per expiry, because a healthy hit ratio hides the spike completely.

## Workflow

1. **Coalesce in-process.** Share one in-flight promise or future per key. This alone cuts duplicates from requests to instances, needs no new infrastructure, and is often enough.
2. **Separate soft and hard expiry.** Store `fresh_until` inside the value and set the Redis TTL much longer. After the soft limit, one caller refreshes while the rest return the old value immediately.
3. **Elect the refresher across instances** with a short lock:

   ```text
   SET lock:home TOKEN NX PX 10000
   DELEX lock:home IFEQ TOKEN        (Redis 8.4+; compare-and-delete script before that)
   ```

   Set the lock expiry above the 99.9th percentile load time. Release only your own token, otherwise a slow loader deletes its successor's lock.
4. **Decide what lock losers do.** With a stale value: serve it. Without one: poll briefly, then fail fast or serve a fallback. Never let them fall through to the origin, which is the original stampede with extra latency.
5. **Jitter TTLs** by 10-20% wherever many keys are written together, such as after a bulk warm-up.
6. **Plan the cold start.** Cap concurrent origin loads globally with a semaphore, warm the top keys before taking traffic, and practise a full flush.

## Decisions

- **Probabilistic early refresh (XFetch)** suits very hot keys where locks are unwelcome. Refresh when `now - delta * beta * ln(rand()) >= expiry`, with `delta` the last load time and `beta` starting at 1. It needs frequent reads, so a rarely read key simply expires.
- **Scheduled refresh** suits a small, known set of expensive keys. It removes user-facing misses entirely, but the job needs an alert, since a dead refresher becomes one large miss later.
- **At the proxy**, nginx offers this without code:

  ```nginx
  proxy_cache_lock on;
  proxy_cache_use_stale updating error timeout;
  proxy_cache_background_update on;
  ```

## Pitfalls

- **nginx gives up after five seconds.** When `proxy_cache_lock_timeout` ends, waiting requests go to the origin *and their responses are not cached*. A 6 s endpoint therefore still stampedes. Raise that value and `proxy_cache_lock_age`.
- **Go `singleflight` shares failure.** If the loader uses the first caller's context, that caller disconnecting cancels the result for everyone. Load with `context.WithoutCancel` plus its own timeout.
- **An error is not cached**, so a failing origin receives every request at once. Cache failures for a second or two.
- **Evictions look like expiries.** If `evicted_keys` rises in `INFO stats`, the fix is memory and not locking.
- **One hot key saturates one shard.** Coalescing protects the origin; a small per-instance cache of a second or so protects the shard.

## Verify

- Baseline: expire the hot key under production-like load and record loader calls, origin CPU and p99. Repeat after the change; loader calls should be one per expiry.
- Kill the lock holder mid-load. Another instance takes over once the lock expires, and callers were served meanwhile.
- Flush a staging cache at peak load. Origin concurrency stays at the semaphore cap.

## References

- [Optimal probabilistic cache stampede prevention (VLDB)](https://www.vldb.org/pvldb/vol8/p886-vattani.pdf)
- [nginx proxy_cache_lock and background updates](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_cache_lock)
- [Go singleflight](https://pkg.go.dev/golang.org/x/sync/singleflight)
