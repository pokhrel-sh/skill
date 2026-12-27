---
name: design-tamper-evident-audit-trails
description: Design audit logs that record who did what and reveal any edit, deletion or truncation, using hash chains, external anchors, write-once storage and separated administration. Use when auditors ask how you know logs were not altered, administrators can delete audit rows, admin actions leave no record, or erasure requests conflict with immutable logs. Not for debugging logs; see design-structured-logging.
license: MIT
metadata:
  subcategory: operations
  technologies: postgresql, s3, cloudtrail
  stage: design
  level: senior
  environment: backend service, cloud
  tools: aws cli, database client
  outputs: event schema, integrity scheme, storage policy, verification job
  related: design-structured-logging, encrypt-and-audit-database-access, preserve-forensic-evidence, implement-data-subject-requests, build-security-detection-rules
  version: '1.0'
  provenance: original
---

# Design tamper-evident audit trails

End state: an independent party can detect a changed, missing or cut-off entry without trusting the people who run the system, and each entry answers who, what, to which object, on whose authority and with what result.

## Workflow

1. **Name the adversary.** Application user, application bug, database administrator and cloud administrator need progressively stronger designs. Tamper evidence means nothing against someone who controls every copy.
2. **Define events by business meaning**: role granted, export downloaded, record viewed, limit changed, support impersonation started. Row-level triggers show changes but lose intent and never see reads.
3. **Fix the schema**: event ID, UTC time, real actor and acting-as identity, action, object, outcome including denials, reason or ticket, request ID, source address, before and after values by reference.
4. **Write in the same transaction as the change**, then ship outward. An audit call after commit loses entries on a crash.
5. **Chain entries** so each commits to its predecessor:

   ```python
   import hashlib, json

   def link(prev_hash: str, event: dict) -> str:
       body = json.dumps(event, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
       return hashlib.sha256(f"{prev_hash}\n{body}".encode()).hexdigest()
   ```

   Hash the stored bytes, or use RFC 8785 canonical JSON if several languages verify.
6. **Anchor the head outside your control** at a fixed interval: a locked bucket in another account, a timestamping service, or the auditor's mailbox. Include the entry count.
7. **Verify on a schedule** from the outside copy, and alert on failure and on a missing anchor.

## Decisions

| Need | Mechanism |
|---|---|
| Stop application-level edits | Insert-only database role, no `UPDATE` or `DELETE` grant |
| Survive a rogue administrator | Stream to a separate account whose admins are different people |
| Regulated retention | S3 Object Lock in compliance mode |
| Prove one entry without revealing others | Merkle tree with inclusion proofs |
| Cloud control plane | CloudTrail log file validation: hourly signed, chained digests |

If the audit write fails: refuse the operation for privileged or regulated actions; allow and queue with an alert for ordinary ones. Decide per action beforehand.

## Pitfalls

- **A chain alone does not reveal truncation.** Removing the last hundred rows leaves a valid shorter chain. Only the external anchor and count expose it.
- **Whoever can rewrite the table can recompute the chain.** Anchoring is the security; hashing is bookkeeping.
- **Concurrent writers fork the chain.** Serialise on the head row, keep one chain per tenant, or batch into Merkle roots. A sequence with gaps from rollbacks is not evidence of deletion.
- **Governance mode can be bypassed** by principals holding `s3:BypassGovernanceRetention`. Compliance mode cannot, not even by root, so test with one-day retention first.
- **A delete marker hides locked objects.** They look gone in a listing while the version still exists; verify by version ID.
- **Personal data in an immutable log** collides with erasure rights. Store opaque subject IDs and keep the mapping, or its key, somewhere deletable. A bare hash of an email address does not achieve this.
- **CloudTrail validation through the CLI works only on files in their original location.**

## Verify

- As database owner in staging, edit one entry, delete one in the middle and drop the last ten; the job reports each case separately.
- `aws cloudtrail validate-logs --trail-arn "$ARN" --start-time "$START"` reports no invalid files.
- Give an auditor only the export and the anchors; they verify without your help.

## References

- [OWASP logging cheat sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)
- [CloudTrail log file integrity validation](https://docs.aws.amazon.com/awscloudtrail/latest/userguide/cloudtrail-log-file-validation-intro.html)
- [S3 Object Lock](https://docs.aws.amazon.com/AmazonS3/latest/userguide/object-lock.html)
- [RFC 8785 JSON canonicalization](https://www.rfc-editor.org/rfc/rfc8785)
