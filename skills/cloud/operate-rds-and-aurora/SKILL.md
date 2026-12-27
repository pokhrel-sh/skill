---
name: operate-rds-and-aurora
description: Run Amazon RDS and Aurora safely through failover, storage growth, connection limits, upgrades and restores. Use on "remaining connection slots are reserved" or storage-full events, when choosing Multi-AZ, readers or Serverless v2, when planning a major version upgrade, or when Extended Support charges appear. Not for query plans; see read-postgresql-query-plans.
license: MIT
metadata:
  subcategory: aws
  technologies: aws, rds, aurora, postgresql, mysql
  stage: operate
  level: senior
  environment: aws
  tools: aws cli, cloudwatch, psql
  outputs: parameter group, failover runbook, upgrade plan, restore drill
  related: fail-over-database-replicas, pool-postgresql-connections-with-pgbouncer, recover-postgresql-point-in-time, design-cloud-backup-strategy
  version: '1.0'
  provenance: original
---

# Operate RDS and Aurora

End state: failover has been rehearsed against the real application, storage and connections alert before they run out, and upgrades happen on your calendar rather than AWS's.

## Discover

- `aws rds describe-db-instances --query 'DBInstances[].[DBInstanceIdentifier,EngineVersion,MultiAZ,BackupRetentionPeriod,MaxAllocatedStorage,DeletionProtection]' --output table`
- Compare each engine version with its end of standard support. Instances not opted out are enrolled in paid Extended Support automatically.
- List instances on the `default.*` parameter group. It cannot be edited, so any tuning during an incident starts with attaching a new group and rebooting.

## Workflow

1. **Attach custom parameter groups at creation.** Check `ParameterApplyStatus` after every edit: static parameters stay `pending-reboot` indefinitely, and a later unrelated reboot applies them by surprise.
2. **Bound connections.** RDS PostgreSQL derives `max_connections` from memory (`LEAST(DBInstanceClassMemory/9531392, 5000)`), and `DBInstanceClassMemory` is already net of the OS share. Raising it trades memory for idle backends. Pool first.
3. **Watch for RDS Proxy pinning.** Session-level `SET`, temporary tables and similar state tie a client to one backend and undo multiplexing. Alarm on `DatabaseConnectionsCurrentlySessionPinned`.
4. **Set storage autoscaling, then alarm anyway.** It starts when free space has been at or below 10% for five minutes, and must wait for the previous storage optimisation to finish, with at most four modifications in 24 hours. A bulk load outruns it. Pre-extend before big imports.
5. **Order Aurora failover targets.** Give the reader that matches the writer's size tier 0 or 1, and analytics readers tier 15. Within a tier Aurora picks the largest, not the least lagged.
6. **Upgrade major versions with a blue/green deployment.** Run the workload against green, run `ANALYZE` there because planner statistics do not survive the upgrade, upgrade extensions separately, then switch over. The default switchover timeout is 300 seconds; if it is exceeded, everything rolls back and blue stays live.
7. **Rehearse failover** with `aws rds reboot-db-instance --force-failover` or `aws rds failover-db-cluster`.

## Pitfalls

- **Clients cling to the dead address.** Endpoints move by DNS. JVM caching or a pool without a maximum lifetime turns a sub-minute failover into a long outage.
- **A restore creates a new instance** with the default parameter group and VPC security group unless you specify others. A restore plan that omits those flags yields a database nobody can reach.
- **Changing backup retention between 0 and any other value causes an outage.**
- **Aurora Serverless v2 set to a 0 ACU minimum may never pause.** An RDS Proxy, logical replication or being the primary of a global database keeps it awake. After a day paused, resuming can take 30 seconds or more.
- **Allocated storage cannot be reduced in place.** A one-off spike with autoscaling becomes a permanent bill, so set `MaxAllocatedStorage` as a real ceiling.
- **Old green environments keep billing**, and so does the renamed old blue after switchover.

## Verify

- Force a failover in staging under load. Record seconds of write errors as the application sees them, not as the RDS event log reports them.
- Restore last night's backup to a new instance and run application smoke queries against it.
- Alarm on `FreeStorageSpace`, `DatabaseConnections` against the computed maximum, `FreeableMemory` and `OldestReplicationSlotLag`.

## Rollback

After a blue/green switchover, writes go only to green. Going back means reverse replication or accepting data loss, so decide the abort criteria before you switch.

## References

- [RDS storage autoscaling](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_PIOPS.Autoscaling.html)
- [Switching a blue/green deployment](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/blue-green-deployments-switching.html)
- [Avoiding RDS Proxy pinning](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/rds-proxy-pinning.html)
- [Aurora Serverless auto-pause](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/aurora-serverless-v2-auto-pause.html)
