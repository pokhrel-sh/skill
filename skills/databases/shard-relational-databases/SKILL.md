---
name: shard-relational-databases
description: Decide whether to shard PostgreSQL or MySQL, choose a shard key and routing layer, and move data online with verification. Use when one primary cannot absorb the write load, when the largest instance is near its limit, when evaluating Citus or Vitess, when one tenant dominates a shard, or when cross-shard queries became slow.
license: MIT
metadata:
  subcategory: operations
  technologies: postgresql, mysql, citus, vitess
  stage: design
  level: staff
  environment: any
  tools: citus, vitess, sql client
  outputs: shard decision record, shard key analysis, migration and resharding plan
  related: partition-large-postgresql-tables, choose-primary-keys-and-identifiers, design-multi-tenant-isolation, migrate-between-database-engines, forecast-service-capacity
  version: '1.0'
  provenance: original
---

# Shard relational databases

End state: a decision backed by headroom figures, a shard key under which nearly all transactions touch one shard, and a rebalancing method that has been exercised before it is needed.

## Try these first

Sharding permanently removes cross-shard foreign keys, cheap joins and simple transactions. Rule out, in order:

1. The top statements by total time. A missing index often looks like a capacity limit.
2. Unused indexes, chatty updates, and large JSON rewrites that inflate write volume.
3. Reads moved to replicas or a cache, if reads are what saturates.
4. Removing data: archive cold rows, or move event and log tables to another store. This **vertical split** frequently buys more time than sharding for much less effort.
5. A larger instance. Compare its price with that of two engineers for two quarters.

Continue if write load, not size alone, will exceed the largest instance within the lead time of the project, which is commonly 6-12 months.

## Workflow

1. **Choose the key from the transactions.** Log or sample them, and calculate for each candidate key the share that touches a single value. Look for above 95 percent. In B2B this is nearly always `tenant_id`; in consumer products, `user_id`.
2. **Check skew**: the largest key's share of writes must fit on one shard with room to spare. If one tenant exceeds that, plan a dedicated shard or a secondary key for it.
3. **Add the key to every table** in the group, and to its primary and foreign keys, while still on one database. Require it in all queries now, and log those lacking it. This is most of the work, and it is reversible.
4. **Separate logical from physical shards.** Hash into a fixed number of logical shards, such as 1,024, and map those to servers in a directory. `hash(key) % server_count` forces nearly all rows to move when a server is added.
5. **Copy small shared tables** to all shards as reference tables.
6. **Move the data online**: snapshot, change stream, verify, brief write pause, switch routing, and keep reverse replication running.

## Decisions

| Option | Choose when |
|---|---|
| Citus | PostgreSQL, tenant-shaped data; distributed tables colocated by key |
| Vitess | MySQL, very large scale; `Reshard` with VDiff and `ReverseTraffic` for rollback |
| Application routing | Clear isolation per tenant, few cross-shard needs, a team willing to own the tooling |
| Distributed SQL engine | Cross-shard transactions are common, and the latency of consensus is acceptable |

## Pitfalls

- **Unique constraints hold only within a shard** unless they include the key. A global unique email needs a lookup table that is itself a service.
- **Auto-increment IDs collide** between shards. Change ID generation before the split.
- **Scatter-gather latency is the slowest shard's.** With 32 shards, a query that is slow 1 percent of the time per shard is slow for 28 percent of requests.
- **Schema changes now run N times** and will at some point succeed on some shards only. Code must tolerate both versions.
- **A consistent backup across shards** needs coordination. Restoring one shard to an earlier time breaks references to the others.
- **Range keys on time** send all writes to the newest shard.
- **Connections multiply**: every application instance holds a pool per shard. Put a proxy between them.

## Verify

- Replay a day of production traffic with the router in log-only mode, and count the queries that would have crossed shards.
- Move a shard under load in staging, with a row-by-row comparison before and after switching.
- Take one shard down, and confirm that only its tenants see errors.
- Exercise the reverse path before the first production cutover.

## References

- [Citus: choosing a distribution column](https://docs.citusdata.com/en/stable/sharding/data_modeling.html)
- [Vitess Reshard](https://vitess.io/docs/reference/vreplication/reshard/)
- [Vitess VDiff](https://vitess.io/docs/reference/vreplication/vdiff/)
