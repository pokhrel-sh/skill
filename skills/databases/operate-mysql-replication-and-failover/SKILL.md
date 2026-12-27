---
name: operate-mysql-replication-and-failover
description: Run MySQL GTID replication with parallel apply and semi-sync, and promote a replica without losing or forking data. Use when Seconds_Behind_Source climbs, when a replica stops with error 1236, 1062 or 1032, when errant GTIDs block a failover, or when planning a source switchover. Not for making application reads tolerate lag; see handle-replication-lag-in-applications.
license: MIT
metadata:
  subcategory: relational
  technologies: mysql
  stage: operate
  level: senior
  environment: linux
  tools: mysql client, mysql shell
  outputs: replication configuration, switchover runbook, lag and divergence alerts
  related: handle-replication-lag-in-applications, fail-over-database-replicas, run-mysql-online-schema-changes, verify-backups-by-restoring
  version: '1.0'
  provenance: original
---

# Operate MySQL replication and failover

End state: replicas keep pace at peak write load, a planned switchover loses nothing, and an unplanned one has a known, monitored loss bound. Syntax is for 8.4, where the older `MASTER`/`SLAVE` statements were removed.

## Baseline configuration

```ini
[mysqld]
gtid_mode = ON
enforce_gtid_consistency = ON
binlog_format = ROW
sync_binlog = 1
innodb_flush_log_at_trx_commit = 1
replica_parallel_workers = 8
replica_preserve_commit_order = ON
super_read_only = ON            # replicas only
sql_require_primary_key = ON
```

`read_only` alone does not stop administrators; `super_read_only` does. Most errant transactions originate from someone "just fixing" a replica.

## Diagnose lag

1. `SHOW REPLICA STATUS\G`: compare `Retrieved_Gtid_Set` with the source's `gtid_executed`. If retrieval lags, the network or the I/O thread is at fault. If only execution lags, the appliers are.
2. Look for **tables without a primary key**. A row event for a 50,000-row delete then scans the table up to 50,000 times. This is the most common cause of a replica stuck at 100 percent of one core.
3. Look for a single huge transaction. Parallel appliers cannot split it; batch the write at the source.
4. See per-worker progress in `performance_schema.replication_applier_status_by_worker`.

Do not alert on `Seconds_Behind_Source` alone. It is NULL when replication is broken, and shows 0 when the I/O thread has stalled on the network with nothing left to apply. Write a heartbeat row every second and measure its age on the replica.

## Workflow

For a planned switchover:

1. Check for errant transactions on the candidate. The result must be empty:

   ```sql
   SELECT GTID_SUBTRACT(@@GLOBAL.gtid_executed, 'SOURCE_GTID_SET');
   ```

2. Stop writers, set `super_read_only = ON` on the old source, and end remaining sessions.
3. On the candidate, run `SELECT WAIT_FOR_EXECUTED_GTID_SET('SOURCE_GTID_SET', 60)`. It returns 0 on success and 1 on timeout.
4. `STOP REPLICA; RESET REPLICA ALL; SET GLOBAL super_read_only = OFF;`
5. Point the other replicas and the old source at it with `CHANGE REPLICATION SOURCE TO ..., SOURCE_AUTO_POSITION = 1`.
6. Move the endpoint, then recycle application pools.

For unplanned failover, fence the old source first, then promote the replica with the largest `gtid_executed`.

## Pitfalls

- **Semi-sync degrades silently.** After `rpl_semi_sync_source_timeout` (10 seconds) without an acknowledgement, the source continues asynchronously. Alert on `Rpl_semi_sync_source_status = OFF`. The guarantee also covers receipt, not visibility to readers.
- **Error 1236** means that the source has purged binary logs the replica needs. Rebuild with the clone plugin or a backup, and keep `binlog_expire_logs_seconds` longer than your longest expected outage.
- **Skipping errors 1062 or 1032** hides divergence. Injecting an empty transaction unblocks the replica but leaves the data different; follow it with a checksum.
- **An old source that rejoins** with transactions nobody else has must be rebuilt, not reattached.
- **Repointing before draining** lets both nodes accept writes for as long as clients cache DNS.
- **Upgrade order**: replicas may run a newer version than the source, but not the reverse.

## Verify

- Run `pt-table-checksum` from the source on a schedule, and expect zero differences.
- Rehearse the switchover quarterly under synthetic load. Record write unavailability, and count acknowledged writes missing afterwards.
- Stop the semi-sync replica in staging and confirm that the degradation alert fires.

## References

- [GTID replication](https://dev.mysql.com/doc/refman/8.4/en/replication-gtids.html)
- [Semisynchronous replication](https://dev.mysql.com/doc/refman/8.4/en/replication-semisync.html)
- [Switching sources during failover](https://dev.mysql.com/doc/refman/8.4/en/replication-solutions-switch.html)
