---
name: choose-redis-data-structures
description: Match a feature such as leaderboards, rate limits, sessions, queues or unique counts to the right Redis type, key layout and atomic operation. Use when Redis memory is high for small objects, when a big key blocks the server, when read-modify-write in Redis loses updates, when CROSSSLOT errors appear, or when a TTL disappears after a write. Not for memory limits and durability; see operate-redis-persistence-and-eviction.
license: MIT
metadata:
  subcategory: nosql
  technologies: redis, valkey
  stage: design
  level: mid
  environment: any
  tools: redis-cli
  outputs: key schema, command set, memory estimate, big-key check
  related: operate-redis-persistence-and-eviction, design-cache-invalidation-strategy, prevent-cache-stampedes, design-distributed-locks-with-fencing
  version: '1.0'
  provenance: original
---

# Choose Redis data structures

End state: every feature uses commands whose cost is bounded, updates are atomic on the server, and each key has a known maximum size and an expiry owner.

## Decisions

| Feature | Structure | Detail that matters |
|---|---|---|
| Object with fields updated separately | Hash | Per-field TTL exists from 7.4 (`HEXPIRE`) |
| Leaderboard, delay queue | Sorted set | `ZADD key GT` keeps the best score; ties sort by member |
| Work queue needing acknowledgement | Stream with a consumer group | Reclaim with `XAUTOCLAIM`; trim with `XADD ... MAXLEN ~ n` |
| Fire-and-forget notification | Pub/Sub | Offline subscribers miss messages |
| Unique visitor count | HyperLogLog | 12 KB at most, 0.81 percent standard error |
| Daily-active flags | Bitmap | Memory follows the **highest offset**, so sparse large IDs waste it |
| Exact membership, intersections | Set | `SINTERCARD ... LIMIT` (7.0+) avoids building the result |
| Fixed-window counter | String with `INCR` and expiry | Set the TTL in the same script |

## Workflow

1. Write down each operation, its rate, and the largest number of elements a key can reach.
2. Name keys `app:entity:id:attribute`. In a cluster, put a hash tag around the shared part, as in `cart:{42}:items`, so that multi-key commands land in one slot. A tag on something with few values creates a hot node.
3. **Stay within the compact encoding for many small objects.** Hashes, sets and sorted sets use a listpack below a configured element count and value size, and convert to a much larger structure once either limit is passed. They never convert back. Check with `OBJECT ENCODING key` and `CONFIG GET *listpack*`.
4. Make compound updates atomic with a Lua script or function. For the counter:

   ```lua
   local n = redis.call('INCR', KEYS[1])
   if n == 1 then redis.call('PEXPIRE', KEYS[1], ARGV[1]) end
   return n
   ```

5. Sample memory with `MEMORY USAGE key SAMPLES 0` on realistic data, and multiply by expected key count.

## Pitfalls

- **`SET` removes an existing TTL** unless you pass `KEEPTTL`, and `HSET` on a field clears that field's TTL. `INCR` and `HINCRBY` keep it.
- **One slow command stalls every client**, because commands execute on a single thread. `KEYS`, `SMEMBERS` or `HGETALL` on a million elements, and `DEL` of a big key, are the usual offenders. Use the `SCAN` family and `UNLINK`.
- **`MULTI` does not roll back.** If the second command fails at run time, the first stays applied.
- **Scores are doubles.** Integers above 2^53 lose precision, so encoding a timestamp plus an ID into a score silently reorders entries.
- **`SCAN` may return duplicates** and guarantees only elements present throughout the iteration.
- **A list used as a queue loses the item** if the worker dies after `LPOP`. Use `LMOVE` to a processing list, or a stream.
- **Streams grow until trimmed**, and acknowledging an entry does not remove it.
- **`EXPIRE` on the whole key** drops all members at once. For a sliding window in a sorted set, trim with `ZREMRANGEBYSCORE` on each call.

## Verify

- Run `redis-cli --bigkeys` and `--memkeys` against staging filled at production scale.
- Check `SLOWLOG GET 25` and `LATENCY DOCTOR` after a load test at peak element counts.
- Test each write path twice and assert the remaining TTL with `PTTL` or `HPTTL`.
- Run the multi-key paths against a real cluster, since a single node never reports CROSSSLOT.

## References

- [Redis data types](https://redis.io/docs/latest/develop/data-types/)
- [HEXPIRE](https://redis.io/docs/latest/commands/hexpire/)
- [Memory optimization](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/memory-optimization/)
