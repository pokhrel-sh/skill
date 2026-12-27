---
name: design-cache-invalidation-strategy
description: Choose how cached data becomes fresh again, and close the races that leave stale values behind until the TTL ends. Use when users see old data after saving, when deleting a cache key does not help, when replicas re-populate stale entries, or when picking between TTL, write-through, versioned keys and CDC. Not for load spikes on expiry; see prevent-cache-stampedes.
license: MIT
metadata:
  subcategory: capabilities
  technologies: redis, any
  stage: design
  level: senior
  environment: backend service
  tools: redis-cli
  outputs: staleness budget, key scheme, invalidation path, race tests
  related: prevent-cache-stampedes, choose-redis-data-structures, capture-database-changes-with-debezium, denormalize-for-read-performance
  version: '1.0'
  provenance: original
---

# Design a cache invalidation strategy

End state: every cached item has a written staleness budget, one owner for its invalidation, and no interleaving of readers and writers that outlives that budget.

## The race to design against

```text
reader: cache miss
reader: SELECT -> price 10
writer: UPDATE price 12, COMMIT
writer: DEL key
reader: SET key 10        <- stale until the TTL, with nothing left to delete it
```

Deleting before the commit is worse, because it invites every reader to do this. Reading from a lagging replica after the delete produces the same outcome without any unlucky timing.

## Workflow

1. **List cached items with a budget each**: "price: 5 s, avatar: 1 day, permissions: 0". A zero budget means read the source, or validate the version on each read.
2. **Give every key a TTL**, even with explicit invalidation. It is the upper bound on bugs you have not found.
3. **Invalidate after commit**, from an after-commit hook. If losing an invalidation is unacceptable, drive it from the change log (CDC or an outbox) so that a crash cannot skip it.
4. **Guard writes with a version** where the budget is short. Store the row version and refuse older values:

   ```lua
   local cur = redis.call('HGET', KEYS[1], 'v')
   if cur and tonumber(cur) >= tonumber(ARGV[1]) then return 0 end
   redis.call('HSET', KEYS[1], 'v', ARGV[1], 'd', ARGV[2])
   redis.call('PEXPIRE', KEYS[1], ARGV[3])
   return 1
   ```

   The writer then *writes* the new version, or a tombstone carrying it, instead of deleting. A plain `DEL` erases the version and reopens the race.
5. **Put a schema version in the key prefix** (`v7:product:42`). During a rolling deploy, old and new code read each other's serialised objects.
6. **For groups, bump a generation** stored in one key and embedded in the member keys. Old entries become unreachable and expire. This avoids scanning by pattern.

## Decisions

| Situation | Approach |
|---|---|
| Staleness of seconds is acceptable | Short TTL alone; the least machinery |
| Read-your-own-writes needed, one writer path | Versioned write from the committing transaction's result |
| Many writers, or direct SQL changes | CDC-driven invalidation |
| Immutable or content-addressed data | Hash in the key, long TTL, no invalidation |
| Lists and search results | Generation key per tenant or collection, plus a short TTL |
| Edge cache | Surrogate-key purge, with `stale-while-revalidate` for soft expiry |

## Pitfalls

- **In-process caches miss messages.** Redis Pub/Sub does not replay, so a reconnecting node keeps entries whose invalidation it never heard. Flush the local cache on every reconnect.
- **Caching inside an open transaction** publishes uncommitted data; a rollback then leaves a value that never existed.
- **Cached "not found" results** hide a newly created row. Give negatives a much shorter TTL and invalidate them on create.
- **Tenant, locale or permission missing from the key** is a data leak and not merely a stale read. Review keys as you would an authorization check.
- **Versions above 2^53 lose precision in Lua.** Use a counter or millisecond timestamp rather than a snowflake ID.

## Verify

- Force the interleaving above in a test, using a barrier between the reader's SELECT and its SET. The final cached value is 12.
- Sample a small share of production hits, compare them with the primary, and export the mismatch rate and age. Alert when age exceeds the item's budget.
- Drop the invalidation consumer's connection for a minute and confirm that nodes converge after it reconnects.

## References

- [Scaling Memcache at Facebook: leases and stale sets](https://www.usenix.org/conference/nsdi13/technical-sessions/presentation/nishtala)
- [Redis client-side caching](https://redis.io/docs/latest/develop/reference/client-side-caching/)
- [RFC 5861, stale-while-revalidate](https://www.rfc-editor.org/rfc/rfc5861)
