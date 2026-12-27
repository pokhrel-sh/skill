---
name: implement-multi-region-disaster-recovery
description: Build a tested recovery path to a second cloud region with pilot light or warm standby, replicated data and a failover that avoids the failed region's control plane. Use when RTO or RPO targets are set, after a regional outage, or when a DR plan has never been run. Not for serving users from several regions at once; see design-multi-region-active-active.
license: MIT
metadata:
  subcategory: operations
  technologies: aws, gcp, azure, aurora, route 53
  stage: implement
  level: staff
  environment: cloud
  tools: terraform, aws cli, dig
  outputs: recovery tier per service, standby region, failover and failback runbook
  related: exercise-disaster-recovery, design-multi-region-active-active, design-cloud-backup-strategy, manage-cloud-dns-and-cutovers
  version: '1.0'
  provenance: original
---

# Implement multi-region disaster recovery

End state: each service has a tier with an agreed RTO and RPO, the standby region runs from the same code, and a named person can start a failover that has been executed at least once this year.

## Decisions

| Strategy | Choose when RTO is | Standing in the second region |
|---|---|---|
| Backup and restore | Many hours | Backups, images, keys and code only |
| Pilot light | Tens of minutes to hours | Live data replica, compute at zero |
| Warm standby | Minutes | Everything, at reduced size |

Tier by business process, not by system. A checkout at warm standby that depends on an identity service at backup-and-restore has the identity service's RTO.

## Workflow

1. **List hidden single-region dependencies**: container registry, CI runners, secrets, DNS control, identity provider, licence servers, the monitoring you would use to run the failover.
2. **Deploy the standby from the same modules** with the region as a variable, in every release. A standby updated only for drills will not start.
3. **Replicate data by store** and record the real lag. Aurora Global Database is asynchronous with an RPO normally in seconds. S3 replication covers only new objects unless you run a batch job; Replication Time Control targets 15 minutes for 99.9% of objects.
4. **Replicate what decrypts it.** Use KMS multi-Region keys and replicated secrets. Ciphertext without its key is not a replica.
5. **Raise quotas in the standby to production size** and reserve capacity for what must start. During a regional event, everybody launches in the same neighbouring region.
6. **Fail over with data-plane operations only.** Pre-create DNS failover records with health checks, or use Application Recovery Controller. Editing Route 53 records depends on a control plane hosted in us-east-1.
7. **Write the decision rule**: who decides, on which evidence, after how many minutes. Most of the lost time in real events is hesitation, so set a time limit.
8. **Fence the old primary** before promoting: block its writes, scale it to zero or revoke credentials. If it comes back alive, two writers diverge.

## Commands to have ready

```bash
# planned, waits for full sync, no data loss
aws rds switchover-global-cluster --region "$DR_REGION" \
  --global-cluster-identifier "$GLOBAL" --target-db-cluster-identifier "$DR_CLUSTER_ARN"

# unplanned, accepts loss of unreplicated writes
aws rds failover-global-cluster --region "$DR_REGION" --allow-data-loss \
  --global-cluster-identifier "$GLOBAL" --target-db-cluster-identifier "$DR_CLUSTER_ARN"
```

## Pitfalls

- **Replication copies mistakes.** A dropped table reaches the standby in a second. DR replicas do not replace point-in-time backups.
- **Services restart into an empty cache** and overwhelm the database. Admit traffic in steps.
- **Queues and in-flight jobs are usually not replicated.** Decide per queue whether producers replay or the messages are lost.
- **Webhooks, partner allowlists and SMTP reputation are tied to addresses.** Register the standby region's egress IPs in advance.
- **Failback is a second migration.** The old primary must be rebuilt as a replica and caught up. Plan it in daylight as a switchover.

## Verify

- Run a game day with access to the primary region's console blocked. Measure RTO from decision to first successful transaction.
- Compare the last committed ID on both sides at failover to get the achieved RPO.
- Alarm on replication lag above half the RPO.
- Serve a small share of read traffic from the standby continuously, so it is known to work today.

## References

- [AWS disaster recovery options](https://docs.aws.amazon.com/whitepapers/latest/disaster-recovery-workloads-on-aws/disaster-recovery-options-in-the-cloud.html)
- [Aurora Global Database switchover and failover](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/aurora-global-database-disaster-recovery.html)
- [Google Cloud DR planning guide](https://docs.cloud.google.com/architecture/dr-scenarios-planning-guide)
- [ARC Region switch](https://docs.aws.amazon.com/r53recovery/latest/dg/region-switch.html)
