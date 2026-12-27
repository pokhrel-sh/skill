---
name: exercise-disaster-recovery
description: Plan and run disaster recovery drills that measure real RTO and RPO, covering region loss, deleted data and locked-out accounts, including failback. Use when a DR plan exists but was never tested, an auditor asks for recovery evidence, or nobody knows how long restoring production would take. Not for building the multi-region topology; see implement-multi-region-disaster-recovery.
license: MIT
metadata:
  subcategory: resilience
  technologies: any, aws, kubernetes, postgresql
  stage: test
  level: senior
  environment: cloud, production
  tools: backup tooling, infrastructure as code, dns
  outputs: drill plan, measured rto and rpo, gap list, updated runbook
  related: implement-multi-region-disaster-recovery, verify-backups-by-restoring, design-cloud-backup-strategy, run-chaos-experiments, design-ransomware-resistant-backups
  version: '1.0'
  provenance: original
---

# Exercise disaster recovery

End state: recovery time and data loss are measured numbers with a date, produced by people who did not write the plan, and every gap found has an owner.

## Workflow

1. **Choose the scenario; they need different plans.** Region loss tests replication. Deleted or corrupted data tests backups, because replication copies the deletion within seconds. A compromised or closed cloud account tests whether backups live in a separate account with separate credentials.
2. **Write the targets being tested** per system: maximum tolerable downtime (RTO) and data loss (RPO), agreed with the business. Clock starts when users are affected, so detection and the decision to fail over count; in practice they often exceed the technical part.
3. **Climb the ladder**

   | Level | Proves |
   |---|---|
   | Tabletop, 90 minutes | Roles, authority to declare, missing contacts |
   | Restore one database into isolation | Backup validity, restore throughput |
   | Rebuild the stack from code in an empty account | Hidden manual setup |
   | Shift a share of live traffic | Capacity, latency, data paths |
   | Full failover, run there for a day or more, fail back | The whole plan |

4. **Forbid the primary.** Block access to the primary region's consoles, wiki, registry, secrets and SSO for participants. Most failures are found here: runbooks stored in the lost region, container images in a single-region registry, a KMS key that does not exist elsewhere.
5. **Order the restore** by dependency: identity and network, secrets and keys, data stores, queues, services, edge. Record start and end for each step.
6. **Measure data loss directly.** Write a timestamped marker row every second before the event; the last one present after recovery is your actual RPO.
7. **Fence the old primary before promoting.** If it returns and still accepts writes, you have two diverging histories.
8. **Rehearse failback.** Reversing replication and reconciling writes is usually longer and riskier than the failover, and most plans omit it.

## Pitfalls

- **Control planes fail with the region.** Creating instances or editing DNS through an API hosted in the affected region may not work. Prefer pre-provisioned capacity and data-plane actions such as health-check-driven routing.
- **Quotas in the standby region** sit at defaults. Everyone else fails over at the same moment too, so on-demand capacity may be absent. Raise limits and reserve the minimum.
- **DNS TTL is advisory.** Some resolvers and long-lived JVM or connection pools hold old addresses for hours. Track how long the old endpoint still receives traffic.
- **Restore speed.** Volumes created from cloud snapshots load lazily, so the database is "up" but slow until blocks are fetched. Time the restore up to normal query latency.
- **Side effects.** A restored copy starts cron jobs, sends e-mail and charges cards. Disable outbound integrations before booting it.
- **Scheduled drills announced to all** test the plan and not detection. Run one a year known only to leadership.

## Verify

- Compare measured RTO and RPO with target per system, and publish both. A miss changes either the architecture or the stated target.
- Validate restored data by row counts, checksums on key tables and a business reconciliation, not by whether the process starts.
- Someone new to the system completed the runbook without asking its author.
- Replication, alarms and backups work in the recovered environment, not just in the original.

## Rollback

Set an abort time before starting. Until the standby takes its first write, returning is just a routing change; afterwards it requires the failback procedure, so make that decision explicitly and log it.

## References

- [AWS Well-Architected: Test disaster recovery implementation](https://docs.aws.amazon.com/wellarchitected/latest/reliability-pillar/rel_planning_for_recovery_dr_tested.html)
- [AWS: Disaster recovery options in the cloud](https://docs.aws.amazon.com/whitepapers/latest/disaster-recovery-workloads-on-aws/disaster-recovery-options-in-the-cloud.html)
