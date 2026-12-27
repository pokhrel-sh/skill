---
name: design-hot-key-and-celebrity-mitigation
description: Find keys, partitions or accounts that attract a disproportionate share of traffic, and spread, cache or isolate them. Use when one shard or Redis node is at 100% while others idle, when DynamoDB throttles below provisioned capacity, when one Kafka partition lags, when a famous user's post slows the feed, or when a counter row serialises writes. Not for many clients refilling one expired entry; see prevent-cache-stampedes.
license: MIT
metadata:
  subcategory: scale
  technologies: redis, dynamodb, kafka, postgresql, cassandra
  stage: optimize
  level: senior
  environment: distributed datastore
  tools: redis-cli, cloudwatch contributor insights
  outputs: skew measurement, mitigation per hot key type, detection alert
  related: prevent-cache-stampedes, design-kafka-topics-and-partitions, resolve-lock-contention, shard-relational-databases, fix-spark-data-skew
  version: '1.0'
  provenance: original
---

# Design hot key and celebrity mitigation

End state: the heaviest key's load is known, stays under the limit of one node by a stated margin, and a new hot key is detected and treated without a deploy.

## Discover

- **Confirm skew.** Compare per-shard load with the average. Adding shards does not help one key, because a key lives on one shard.
- Redis: `redis-cli --hotkeys` works only when `maxmemory-policy` is an LFU policy. Otherwise sample keys in the client. Do not leave `MONITOR` running on a busy node, since it cuts throughput sharply. Check `--bigkeys` too; a hot node may be serving one 20 MB value.
- DynamoDB: Contributor Insights lists the most accessed and most throttled keys. A partition is limited to 3,000 read and 1,000 write units per second, however large the table's capacity.
- Kafka: compare bytes in per partition; lag on one partition is the visible symptom.
- PostgreSQL: many sessions waiting on `transactionid` or `tuple` locks for one row.

## Decisions

| Hot because of | Do |
|---|---|
| Reads of a rarely changing value | In-process cache for 1 to 5 s. Origin load falls to instances divided by lifetime: 200 instances at 1 s give 200 reads/s regardless of traffic |
| Reads that must be fresh | Several copies of the key (`cfg:{0..9}`), read a random one, write all |
| Increments | Split into N sub-counters, add to a random one, sum on read. Choose N = peak writes / safe writes per key |
| Appends under one partition key | Add a suffix computed from the item (`post#91#07`), so a single item stays findable; list by querying all suffixes |
| Ordered stream for one entity | Order prevents splitting. Cut the work per message, batch, or give that entity a dedicated topic |
| Date or status as partition key | Redesign the key. All current traffic goes to today's partition by construction |

## Fan-out for followers

- *On write*: copy the post into each follower's feed. Quick reads, but 50 million writes for one celebrity post.
- *On read*: merge the followed accounts' posts when the feed is opened. Cheap writes, slow for users following thousands.
- *Hybrid*: write for normal accounts, and merge the few large ones at read time. Set the threshold where fan-out no longer finishes within your freshness target: followers / write throughput. At 100,000 feed writes per second and a 10-second target, that is 1 million followers. Fan out only to recently active followers.

## Workflow

1. Measure the share of the top 10 keys and extrapolate to the next event.
2. Apply the cheapest suitable row above to the top key only. Splitting every key multiplies read cost for the 99.9% that are cold.
3. Keep the set of split keys in configuration that every reader and writer loads. **Readers must know a key is split before any writer uses the split form**, so roll out readers first.
4. Set a per-key concurrency limit as the last defence, so one key degrades alone.

## Pitfalls

- **DynamoDB adaptive capacity** can isolate a hot item, yet never lifts the per-partition ceiling, and does not split an item collection when a local secondary index exists.
- **Random suffixes** make idempotent updates and point reads impossible. Derive the suffix from the item's ID.
- **Local caches expire together** after a deploy. Add jitter.
- **Cluster hash tags** such as `{tenant1}:*` force a whole tenant to one Redis slot.
- **Global secondary indexes have their own hot partitions**, and a throttled index throttles writes to the table.
- **Salting Kafka keys** to spread load removes per-entity order. Confirm that consumers tolerate it.

## Verify

- Replay traffic with a skewed distribution (Zipf, not uniform). Uniform load tests never show this problem.
- After the change, maximum shard load divided by mean is below your target, for example 1.5.
- Alert on that ratio and on any key above 30% of the single-node limit.
- For split counters, compare the sum with an independent count after a run.

## References

- [DynamoDB burst and adaptive capacity](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/burst-adaptive-capacity.html)
- [DynamoDB partition key design](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/bp-partition-key-design.html)
- [redis-cli: scanning for big keys and hot keys](https://redis.io/docs/latest/develop/tools/cli/)
- [Scaling Memcache at Facebook](https://www.usenix.org/system/files/conference/nsdi13/nsdi13-final170_update.pdf)
