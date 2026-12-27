---
name: design-cloud-backup-strategy
description: Design cloud backups that survive deletion, ransomware and a compromised administrator, with immutable copies in a separate account and automatic restore tests. Use when backups live beside the data they protect, when setting retention, when choosing vault lock settings, or when nobody has restored recently. Not for database restore commands; see recover-postgresql-point-in-time.
license: MIT
metadata:
  subcategory: operations
  technologies: aws, azure, gcp, aws backup
  stage: design
  level: senior
  environment: cloud
  tools: aws cli, terraform
  outputs: backup policy matrix, isolated vault, restore test schedule
  related: verify-backups-by-restoring, implement-multi-region-disaster-recovery, design-data-retention-and-archival, recover-postgresql-point-in-time
  version: '1.0'
  provenance: original
---

# Design a cloud backup strategy

End state: every data store has a stated recovery point and retention, one copy cannot be deleted by any administrator of the source account, and restores are proven by machine every week.

## Discover

- List all stores, including the ones backup tools skip: object storage, search indexes, queues, SaaS tools (source control, tickets, identity), DNS zones, secrets and Terraform state.
- For each, write down who could destroy both the data and its backup today. One name in both columns is the finding.

## Workflow

1. **Set the matrix with the business**: recovery point, retention, restore time and legal hold per data class. Derive frequency from it, not from the tool's default.
2. **Use continuous backup for databases** (point-in-time, typically up to 35 days) and periodic snapshots beyond that window.
3. **Copy to a separate account** in the organization, in another Region if the DR plan needs it. Administrators of production have no role there.
4. **Make that copy immutable.**

   | Cloud | Mechanism | Point of no return |
   |---|---|---|
   | AWS | Backup Vault Lock, compliance mode, or a logically air-gapped vault | After a grace period of at least 72 hours, nobody can change it, AWS included |
   | Azure | Immutable vault | Locking the setting is irreversible |
   | Google Cloud | Backup vault with enforced minimum retention | Backups cannot be deleted before it ends |

   Governance mode in AWS can be removed by someone with enough permission, so it guards against accidents, not attackers.
5. **Test the lock with short retention first.** A compliance lock with a 10-year minimum on the wrong plan is a 10-year bill.
6. **Encrypt with a customer-managed key**, usable from the backup account. Most resource types encrypted with an AWS managed key cannot be copied to another account at all.
7. **Alert on absence.** Alarm when a resource has had no successful recovery point within its objective, as well as when a job fails. A resource missing from the selection never fails.
8. **Automate restore tests** with AWS Backup restore testing or a scheduled job, followed by a real check: row counts, newest record time, application start-up.

## Pitfalls

- **Deleting the KMS key destroys every backup it encrypted.** Protect key deletion as strictly as the vault, and alarm on `ScheduleKeyDeletion`.
- **Replication and versioning are not backups.** They follow deletions, corruption or a lifecycle rule. Versioning with an administrator who can purge versions protects nothing.
- **Tag-selected plans miss untagged resources.** Reconcile protected resources against the inventory every day.
- **AWS Backup for S3 requires bucket versioning and EventBridge events.** Turning off either one stops continuous backup, and versions add storage cost.
- **Default job windows are generous**: 8 hours to start, 7 days to complete. A "daily" backup can be more than a day old.
- **Snapshots of several stores are not one moment.** A database restored to 02:00 and files to 02:40 disagree. Quiesce, or write a reconciliation step.
- **Restored data revives deleted people.** Keep a list of erasure requests and re-apply it after a restore.

## Verify

- As a production administrator, try to delete a recovery point in the isolated vault. It is refused.
- Restore the largest database and time it. Restore time, not backup time, decides whether you meet the objective.
- Restore into an empty account with no access to production. This exposes missing keys, images and secrets.
- Report the share of resources with a tested restore in the last 90 days.

## References

- [AWS Backup Vault Lock](https://docs.aws.amazon.com/aws-backup/latest/devguide/vault-lock.html)
- [Restore testing](https://docs.aws.amazon.com/aws-backup/latest/devguide/restore-testing.html)
- [Azure immutable vault](https://learn.microsoft.com/en-us/azure/backup/backup-azure-immutable-vault-concept)
- [Google Cloud backup vault](https://docs.cloud.google.com/backup-disaster-recovery/docs/concepts/backup-vault)
