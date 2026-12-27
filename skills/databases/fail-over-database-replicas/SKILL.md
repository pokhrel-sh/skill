---
name: fail-over-database-replicas
description: Promote a database replica during an outage or planned maintenance without split brain or unnoticed data loss, with PostgreSQL commands and generic rules. Use when a primary is down, when planning a switchover, when two nodes both accept writes, when clients keep connecting to the old primary, or when evaluating Patroni or managed failover. Not for MySQL GTID steps; see operate-mysql-replication-and-failover.
license: MIT
metadata:
  subcategory: operations
  technologies: postgresql, patroni
  stage: operate
  level: senior
  environment: linux
  tools: psql, pg_rewind, patronictl
  outputs: failover runbook, data loss estimate, client configuration, rehearsal record
  related: operate-mysql-replication-and-failover, handle-replication-lag-in-applications, recover-postgresql-point-in-time, exercise-disaster-recovery, implement-multi-region-disaster-recovery
  version: '1.0'
  provenance: original
---

# Fail over database replicas

End state: exactly one node accepts writes, the amount of lost data is stated in bytes or transactions, clients reach the new primary without a deploy, and redundancy has been restored.

## Workflow

1. **Decide whether to fail over at all.** If the primary will be back within minutes and the replica is behind, waiting can be cheaper than losing acknowledged writes. Set the time limit for that decision in the runbook, not during the incident.
2. **Fence the old primary before promoting.** Stop the instance, remove its network route, or revoke its lease. "It does not respond to me" is not fencing: it may still be serving clients on the other side of a partition.
3. **Pick the most advanced replica.** On each one:

   ```sql
   SELECT pg_last_wal_receive_lsn(), pg_last_wal_replay_lsn(),
          pg_last_xact_replay_timestamp();
   ```

   If the old primary's disk is readable, the difference from its last WAL position is your loss, and archiving the remaining segments may reduce it to zero.
4. **Promote** with `SELECT pg_promote()`, or `patronictl failover`. Never promote a Patroni member by hand, since the cluster manager will contest it.
5. **Redirect clients**, then confirm from the application side that writes succeed.
6. **Repair the rest**: point remaining replicas at the new timeline, rebuild the old primary with `pg_rewind` or a fresh base backup, and take a new backup at once.
7. **Reconcile lost writes.** Save the old primary's data directory before rewinding, because it holds the only copy of transactions that were not replicated.

For planned switchovers, drain writes first and check that replay has reached the primary's final position. The loss is then zero.

## Prepare in advance

- **Clients**: list all hosts and let the driver find the writer. For libpq, `host=a,b target_session_attrs=read-write`; for JDBC, `targetServerType=primary`. With DNS switching, set a low TTL and check runtime caching (the JVM's `networkaddress.cache.ttl`).
- **`pg_rewind` needs `wal_log_hints = on` or data checksums** enabled before the failure. Checksums are the `initdb` default from version 18.
- **Logical slots** disappear on failover before version 17. From 17, create them with failover enabled and set `sync_replication_slots = on` on the standby, or CDC consumers will need a new snapshot.
- **Capacity**: the replica needs the same size and settings as the primary.

## Decisions

| Loss tolerance | Replication |
|---|---|
| Seconds | Asynchronous |
| None for acknowledged commits | `synchronous_standby_names = 'ANY 1 (s1, s2)'` with at least two standbys |

With one synchronous standby, its failure halts all commits on the primary.

## Pitfalls

- **A cancelled synchronous wait is still a commit.** The client gets a warning, while the transaction is durable locally and visible to others, and may be missing after failover.
- **Promoted servers start with empty activity counters.** Autovacuum does not know about existing dead rows, so run `ANALYZE` and `VACUUM` on the busiest tables.
- **The cache is cold for the primary's workload.** Expect raised latency, and add load gradually if possible.
- **Sequences may jump ahead** by up to 32 values. This is harmless unless somebody assumes that there are no gaps.
- **Two-node automatic failover without a third vote** cannot tell a dead peer from a broken link.
- **Pools hold dead sockets** until the TCP timeout. Set keepalives and a connection lifetime.

## Verify

- Rehearse with `kill -9` and with a network partition, as the second is what exposes missing fencing. Write numbered rows continuously and compare acknowledged with surviving ones.
- `SELECT pg_is_in_recovery()` is false on exactly one node.
- Record time to detect, to decide, to promote and to first successful client write.

## References

- [PostgreSQL failover](https://www.postgresql.org/docs/current/warm-standby-failover.html)
- [pg_rewind](https://www.postgresql.org/docs/current/app-pgrewind.html)
- [Logical replication failover](https://www.postgresql.org/docs/current/logical-replication-failover.html)
- [Patroni documentation](https://patroni.readthedocs.io/en/latest/)
