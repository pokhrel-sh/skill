---
name: implement-distributed-rate-limiting
description: Enforce request quotas across many instances with atomic Redis counters or GCRA, sensible keys and honest 429 responses. Use when limits multiply with the number of pods, when bursts pass at window edges, when a client stays blocked forever, or when adding per-tenant API quotas. Not for shedding load by server capacity; see implement-backpressure.
license: MIT
metadata:
  subcategory: capabilities
  technologies: redis, lua
  stage: implement
  level: mid
  environment: backend service
  tools: redis-cli, load generator
  outputs: limiter, key and quota policy, 429 contract, load test
  related: implement-backpressure, choose-redis-data-structures, design-api-gateway-layer, prevent-graphql-n-plus-one-and-abuse
  version: '1.0'
  provenance: original
---

# Implement distributed rate limiting

End state: a caller's quota is the same whichever instance answers, rejected callers learn when to return, and a limiter outage has a chosen effect.

## Decisions

| Algorithm | Choose when | Cost |
|---|---|---|
| Fixed window | Billing-style quotas ("10,000 per day") | Up to twice the limit passes around a window edge |
| Sliding window counter | General API limits; two counters, weighted | Approximate |
| GCRA or token bucket | Smooth spacing plus a defined burst | Needs a script on most versions |
| Sorted-set log | Small limits that must be exact | One entry per request; memory grows with the limit |

**Limiter unreachable:** fail open for normal reads, with an alert; fail closed for login, SMS and anything that costs money. Bound the wait to a few tens of milliseconds, because the limiter sits in front of every request.

## Workflow

1. **Pick the identity.** After authentication use account or API key, not IP. Before authentication use IP, taken from the trusted end of `X-Forwarded-For`. The leftmost value is written by the client. Group IPv6 by /64, since one host controls the whole block.
2. **Make check and count one atomic step.** `GET` then `INCR` lets concurrent requests through together. From Redis 8.8 a fixed window is one command:

   ```text
   INCREX rl:{acct_42}:search BYINT 1 UBOUND 100 EX 60 ENX
   -> [new_value, actual_increment]     actual_increment = 0 means reject
   ```

   `ENX` sets the expiry only when the window opens. Without it, each request extends the window.
3. **On older versions, or for GCRA, use a script.** `ARGV[1]` is milliseconds per request and `ARGV[2]` the burst.

   ```lua
   local t = redis.call('TIME')
   local now = t[1] * 1000 + math.floor(t[2] / 1000)
   local interval, burst = tonumber(ARGV[1]), tonumber(ARGV[2])
   local tat = math.max(tonumber(redis.call('GET', KEYS[1]) or now), now)
   local wait = tat + interval - interval * burst - now
   if wait > 0 then return {0, math.ceil(wait)} end
   redis.call('SET', KEYS[1], tat + interval, 'PX', math.ceil(tat + interval - now))
   return {1, 0}
   ```

   Time comes from Redis, so skewed application clocks do not matter.
4. **Charge by cost.** A bulk export and a lookup should not spend the same unit. Pass a weight in place of 1.
5. **Answer with 429 and `Retry-After`** in seconds. The `RateLimit` and `RateLimit-Policy` headers are still an IETF draft whose syntax has changed between versions, so document whichever form you send.
6. **Roll out in shadow mode**: count and log would-be rejections for a week, then set limits from the observed 99th percentile per customer tier.

## Pitfalls

- **`INCR` followed by a separate `EXPIRE`** leaves an immortal counter if the process dies between them. That caller is blocked until someone deletes the key.
- **Eviction resets quotas.** Under an `allkeys-*` policy, memory pressure drops counters. Keep limiter keys on an instance with `noeviction`, or accept the leak knowingly.
- **Fixed windows synchronise clients.** Everyone returns at second zero. Add jitter to `Retry-After`.
- **Multi-key scripts fail in cluster mode** with `CROSSSLOT` unless keys share a hash tag, as in `{acct_42}`.
- **Active-active replication enforces bounds locally**, so two regions can jointly exceed the cap.
- **Limiting behind a CDN** without restoring the client address puts all users in a handful of buckets.

## Verify

- Send twice the limit from several processes against different instances. Accepted requests equal the limit within the algorithm's stated error.
- Straddle a window boundary with a burst and confirm that the result matches the design you chose.
- Stop Redis under load: latency stays within the bound, and each route shows its documented fail mode.
- `redis-cli --scan --pattern 'rl:*'` followed by `TTL` on samples shows no `-1`.

## References

- [Redis INCREX and the window counter pattern](https://redis.io/docs/latest/commands/increx/)
- [RateLimit header fields draft](https://datatracker.ietf.org/doc/draft-ietf-httpapi-ratelimit-headers/)
- [RFC 6585, status code 429](https://www.rfc-editor.org/rfc/rfc6585#section-4)
