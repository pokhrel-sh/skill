---
name: design-kafka-topics-and-partitions
description: Choose Kafka topic boundaries, keys, partition counts, replication, retention and compaction so ordering and scale survive growth. Use when creating topics, when one partition is hot, when ordering broke after adding partitions, when joins miss matches between Python and Java producers, or when compacted topics keep old values. Not for client tuning; see tune-kafka-producers-and-consumers.
license: MIT
metadata:
  subcategory: streaming
  technologies: kafka
  stage: design
  level: senior
  environment: kafka
  tools: kafka cli
  outputs: topic specification, key choice, partition count calculation, retention settings
  related: tune-kafka-producers-and-consumers, operate-kafka-clusters, implement-transactional-outbox-with-kafka, evolve-dataset-schemas, design-event-driven-architecture
  version: '1.0'
  provenance: original
---

# Design Kafka topics and partitions

End state: each topic has a written key, partition count, retention and durability setting, with the reason for each. The partition count is chosen to last, because it is the hardest thing to change. Defaults below are from Kafka 4.4.

## Workflow

1. **Split topics by ordering need and by consumer interest.** Events that must be read in order relative to one another share a topic and a key. Different entities with different retention or access rules do not share a topic.
2. **Choose the key as the smallest entity that needs ordering**, usually an account or order ID. Then check skew on real data: if the top key exceeds the throughput one consumer can handle, no partition count helps and the key must become finer.
3. **Calculate partitions.** Measure throughput of one producer partition `P` and one consumer instance `C`, including the consumer's database writes, then take `max(target / P, target / C)`. The consumer side normally decides. Size for expected peak in 2-3 years, and round to a number with many divisors, such as 12, 24 or 48.
4. **Create it explicitly:**

   ```bash
   kafka-topics.sh --bootstrap-server "$BOOTSTRAP" --create \
     --topic billing.invoice.v1 --partitions 24 --replication-factor 3 \
     --config min.insync.replicas=2 --config retention.ms=604800000
   ```

5. **Pick cleanup by meaning.** `delete` for facts, `compact` for latest state per key, `compact,delete` for state that may expire.
6. **Turn off `auto.create.topics.enable`.** It defaults to true, so a typo in a topic name creates a single-partition topic with weak durability.

## Decisions

| Question | Rule |
|---|---|
| Replication | 3 replicas with `min.insync.replicas=2`. The default of 1 lets `acks=all` succeed with only the leader holding the data |
| Large payloads | Above roughly 1 MB, store the object elsewhere and send a reference |
| Many small tenants | One topic keyed by tenant. A topic per tenant multiplies partitions and rebalance work |
| Unbounded consumers, no ordering | Consider share groups (Kafka 4.2+ in production), where consumers can outnumber partitions |

## Pitfalls

- **Adding partitions reroutes keys.** The partition is a hash modulo the count, so an existing key can move. Order across the change is lost, keyed joins and state stores stop matching, and in a compacted topic the old value stays forever in the old partition. For keyed topics, create a new topic and migrate.
- **Partitions cannot be removed.** The count only goes up.
- **Java and librdkafka hash differently.** Java uses murmur2. librdkafka clients (Python, Go, .NET) default to `consistent_random`, which is CRC32. The same key lands on different partitions, and stream joins silently miss. Set `partitioner=murmur2_random` in librdkafka clients.
- **Retention works on closed segments.** On a quiet topic, data can outlive `retention.ms`, because age is judged by the newest timestamp in the segment. Before 4.0 one record stamped far in the future could hold a segment almost indefinitely; since then `message.timestamp.after.max.ms` rejects records more than an hour ahead.
- **Compaction is not immediate uniqueness.** The active segment is never compacted, so readers always see duplicates per key. Tombstones are removed after `delete.retention.ms` (24 hours), and a consumer rebuilding state more slowly than that will keep deleted keys.
- **`.` and `_` collide in metric names.** `a.b` and `a_b` map to the same metric, so choose one separator.

## Verify

- Produce a realistic key sample and compare bytes per partition with `kafka-log-dirs.sh --describe`. The largest should be within about twice the median.
- `kafka-topics.sh --describe` shows the intended replication, `min.insync.replicas` and policy, not inherited defaults.
- Produce one key from each client language and confirm the same partition number.
- Consume from the beginning at full speed and confirm the time to catch up is acceptable.

## References

- [Topic configuration](https://kafka.apache.org/44/configuration/topic-configs/)
- [Basic Kafka operations](https://kafka.apache.org/44/operations/basic-kafka-operations/)
- [librdkafka configuration](https://github.com/confluentinc/librdkafka/blob/master/CONFIGURATION.md)
