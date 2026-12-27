---
name: design-multi-region-active-active
description: Decide per dataset how several regions accept writes at once, how conflicts are avoided, and how traffic leaves a failing region. Use when latency or availability targets call for serving writes from more than one region, when DynamoDB global tables or multi-region databases are considered, when users see edits overwritten across regions, or when failover capacity is uncertain. Not for a standby region and recovery runbooks; see implement-multi-region-disaster-recovery.
license: MIT
metadata:
  subcategory: scale
  technologies: dynamodb, cockroachdb, spanner, kafka, dns
  stage: design
  level: staff
  environment: multi-region cloud
  tools: fault injection, traffic routing
  outputs: data placement table, conflict policy, evacuation procedure, capacity rule
  related: implement-multi-region-disaster-recovery, choose-consistency-models, design-conflict-free-replicated-data, design-high-availability-topology, exercise-disaster-recovery
  version: '1.0'
  provenance: original
---

# Design multi-region active-active

End state: each dataset has a write policy that prevents or resolves conflicts, any region can be switched off within minutes using mechanisms that do not depend on it, and the others carry its load without scaling first.

## Decisions

**Question the requirement.** Active-active roughly multiplies data cost and adds a permanent class of bugs. For read latency alone, regional read replicas and a CDN suffice. For recovery in an hour, a warm standby is simpler.

**Then place each dataset.**

| Write policy | Fits | Consequence |
|---|---|---|
| Home region per user or tenant, others forward | Most business data | No conflicts. Users far from home pay a round trip, and evacuation means moving homes |
| Synchronous quorum over three regions | Balances, uniqueness, entitlements | Every write waits for another region |
| Asynchronous, last writer wins | Presence, preferences, sessions | Concurrent edits vanish without error |
| Mergeable types or append-only | Carts, activity, counters | Bounds cannot be enforced |

## Workflow

1. **Measure round trips between the candidate regions** and count sequential strong operations per request. Four of them at 80 ms are 320 ms, whatever the database vendor promises.
2. **Classify data** with the table. If two datasets are written in one transaction, they need the same policy and the same home.
3. **Read the product's fine print.** DynamoDB global tables show the range:
   - Default mode (eventual): last writer wins on the *whole item*, conditional writes check only the local copy, and a transaction is atomic only in its own region, so others can see half of it.
   - Strong mode: exactly three regions (one may be a witness), zero data loss for acknowledged writes, but no transactions, TTL or local secondary indexes, and concurrent writers can receive `ReplicatedWriteConflictException`.
4. **Size for loss.** With N regions, each may run at most (N-1)/N of its capacity at peak: 50% for two, 66% for three, minus headroom. Autoscaling during an evacuation competes with every other customer doing the same.
5. **Evacuate with data-plane actions.** Route 53 record changes go through a control plane in us-east-1. Prefer health-check failover or routing controls prepared in advance. Accelerated recovery for public zones restores record changes within about 60 minutes, and must be enabled before the event.
6. **Keep each region self-sufficient**: secrets, images, feature flags, identity provider, CI runners. A single call to a "global" service in one region ties them together.
7. **Define failback.** The returning region has old data and cold caches. Let replication catch up, compare, then return traffic in steps.

## Pitfalls

- **Unique usernames and sequence IDs** conflict when created in both regions. Route those creations to one region, or include the region in the ID.
- **Replication loops** when events are mirrored both ways. Kafka MirrorMaker 2's default policy prefixes topics with the source cluster to prevent this; the identity policy removes that protection.
- **Jobs that run once per region** now send every email twice. Assign each job a home.
- **Session read after a DNS shift.** The user lands where their last write has not arrived. Carry a version, or keep users sticky.
- **Residency.** Replicating personal data to all regions may break contractual or legal limits. Confirm with counsel before choosing the topology.

## Verify

- Evacuate one region under real peak load every quarter, and record the time and the error count.
- Write the same record in two regions within the replication delay, and compare the result with the policy.
- Pause replication by fault injection, and check that lag alerts fire and the amount of data at risk is known.
- Block all traffic to the primary cloud region from staging and look for hidden calls.

## References

- [DynamoDB global tables, eventual consistency mode](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/global-tables-mrec.html)
- [DynamoDB global tables, strong consistency mode](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/global-tables-mrsc.html)
- [Route 53 accelerated recovery](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/accelerated-recovery.html)
- [Kafka geo-replication](https://kafka.apache.org/documentation/#georeplication)
