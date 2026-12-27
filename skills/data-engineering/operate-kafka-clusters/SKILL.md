---
name: operate-kafka-clusters
description: Run KRaft-based Kafka clusters through rolling restarts, upgrades, broker replacement, partition reassignment and disk pressure without losing data. Use when partitions are under-replicated, when producers get NotEnoughReplicas, when a broker disk is filling, when a new broker gets no traffic, or when planning a Kafka 3.x to 4.x upgrade. Not for client settings; see tune-kafka-producers-and-consumers.
license: MIT
metadata:
  subcategory: streaming
  technologies: kafka
  stage: operate
  level: senior
  environment: kafka
  tools: kafka cli, jmx
  outputs: health dashboard, rolling restart runbook, reassignment plan, upgrade plan
  related: design-kafka-topics-and-partitions, tune-kafka-producers-and-consumers, exercise-disaster-recovery, write-burn-rate-alerts
  version: '1.0'
  provenance: original
---

# Operate Kafka clusters

End state: any single broker can be stopped at any time without rejected writes, and each maintenance task has a health gate between steps. Written for KRaft clusters on Kafka 4.x. ZooKeeper mode no longer exists there.

## Watch these first

| Signal | Healthy | Meaning when not |
|---|---|---|
| `ReplicaManager,name=UnderMinIsrPartitionCount` | 0 | `acks=all` writes are failing now. Page |
| `ReplicaManager,name=UnderReplicatedPartitions` | 0 outside maintenance | Redundancy is reduced. The *lagging* broker is usually another one than the one reporting |
| `KafkaController,name=OfflinePartitionsCount` | 0 | Partitions with no leader. Page |
| `KafkaController,name=ActiveControllerCount`, summed | 1 | Quorum trouble. Check `kafka-metadata-quorum.sh describe --status` |
| `KafkaRequestHandlerPool,name=RequestHandlerAvgIdlePercent` | above about 0.3 | Brokers are saturated |
| Free disk per log directory | enough for one failed broker's share | See disk pressure |

## Workflow

### Rolling restart

1. Confirm no topic would drop below its minimum: `kafka-topics.sh --describe --at-min-isr-partitions` returns nothing. A topic with replication factor equal to `min.insync.replicas` will reject writes during every restart.
2. Stop one broker with SIGTERM, so leadership moves before shutdown. SIGKILL forces log recovery at start.
3. Start it and wait until `UnderReplicatedPartitions` is 0 across the *cluster*, not only on that broker.
4. Restart controllers one at a time and the active controller last.

### Disk pressure

1. Find the owner: `kafka-log-dirs.sh --describe`, sorted by size.
2. Reduce `retention.ms` or `retention.bytes` on that topic with consumer owners' agreement. Deletion works on closed segments and is checked every 5 minutes, so expect a delay.
3. Never delete segment files by hand. The broker takes the directory offline or serves gaps.
4. If skew is the cause, reassign partitions. Copying needs space on the target *before* the source is released.

### Move partitions

A new broker receives only newly created partitions. Generate a plan, save the printed current assignment for rollback, then run it with a throttle:

```bash
kafka-reassign-partitions.sh --bootstrap-server "$BOOTSTRAP" \
  --reassignment-json-file plan.json --execute --throttle 50000000
kafka-reassign-partitions.sh --bootstrap-server "$BOOTSTRAP" \
  --reassignment-json-file plan.json --verify
```

`--verify` is also what removes the throttle. If nobody runs it, ordinary replication stays limited, and weeks later a busy hour causes under-replication with no visible reason. The throttle must exceed the incoming write rate, or the copy never catches up.

## Pitfalls

- **Eligible Leader Replicas changes where `min.insync.replicas` lives.** It is on by default for clusters created with 4.1 or later. Broker-level overrides are removed and refused, so set the value on the cluster default or the topic.
- **Combined broker and controller nodes** are documented as unsuitable for critical deployments. Run 3 or 5 dedicated controllers.
- **Unclean leader election** restores availability by discarding acknowledged records. Make it a named decision for one topic, never a cluster default.
- **Upgrading from ZooKeeper requires a stop at 3.9** to migrate to KRaft. There is no direct route to 4.x.
- **The upgrade is not complete after the binaries.** Finalise with `kafka-features.sh upgrade --release-version 4.4` once stable, and treat that as the point of no easy return.

## Verify

- Stop a broker in staging at production-like load: producers with `acks=all` show no errors and only a short latency rise.
- After a reassignment, `kafka-configs.sh --describe --entity-type brokers` lists no `replication.throttled.rate`.
- Leaders are balanced within about 10% between brokers.
- Restore a cluster's topics and ACLs from version-controlled definitions into an empty cluster at least once.

## References

- [Basic Kafka operations](https://kafka.apache.org/44/operations/basic-kafka-operations/)
- [Monitoring](https://kafka.apache.org/44/operations/monitoring/)
- [KRaft operations](https://kafka.apache.org/44/operations/kraft/)
- [Eligible leader replicas](https://kafka.apache.org/44/operations/eligible-leader-replicas/)
