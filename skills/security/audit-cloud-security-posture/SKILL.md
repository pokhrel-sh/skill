---
name: audit-cloud-security-posture
description: Run a read-only security review of cloud accounts and produce a short prioritised fix list covering identity, public exposure, logging and data access. Use when inheriting an AWS, Azure or GCP estate, preparing for SOC 2 or due diligence, a scanner printed thousands of failed checks, or a public bucket or snapshot was found. Not for tracing multi-step role abuse; see prevent-privilege-escalation-paths.
license: MIT
metadata:
  subcategory: infrastructure
  technologies: aws, prowler, azure, gcp
  stage: discover
  level: senior
  environment: cloud
  tools: aws cli, prowler
  outputs: account inventory, prioritised findings, preventive policies, exception register
  related: prevent-privilege-escalation-paths, design-aws-iam-least-privilege, secure-and-optimize-s3-buckets, structure-aws-multi-account-organizations, build-security-detection-rules
  version: '1.0'
  provenance: original
---

# Audit cloud security posture

End state: ten or so ranked findings with owners, the top exposures closed, and organisation policies that make them hard to reintroduce.

## Workflow

1. **Get written approval and a read-only role.** On AWS, attach `SecurityAudit` and `ViewOnlyAccess`. Do not audit with an administrator's session.
2. **Establish the boundary**: all accounts from the organisation, plus ones on personal cards found through billing and expense records. Enumerate every enabled region; forgotten resources sit in unused ones.
3. **Check in this order**, since each item is worse than the next:

   ```bash
   aws iam get-account-summary
   aws iam generate-credential-report
   aws iam get-credential-report --query Content --output text | base64 -d
   aws cloudtrail describe-trails --include-shadow-trails
   aws ec2 describe-snapshots --owner-ids self --restorable-by-user-ids all
   aws ec2 describe-images --owners self --filters Name=is-public,Values=true
   ```

   - Root user with access keys or without MFA.
   - Human users holding long-lived keys, and keys idle for 90 days.
   - Trust policies that admit other accounts, wildcards, or an identity provider without a subject condition.
   - Storage, snapshots, images, databases, queues and functions readable by anyone.
   - Audit logging absent, single-region, or stored where the audited account can delete it.
4. **Run a benchmark tool for breadth**, limited at first: `prowler aws --severity critical high --output-formats csv json-ocsf`.
5. **Combine findings.** A medium "port open" and a medium "role too broad" on the same instance form one critical. Exposure, reachable weakness and valuable permissions together set the priority.
6. **Fix through infrastructure code**, then prevent: account-level S3 Block Public Access, default IMDSv2, region restriction, and service control policies denying the disabling of logs.
7. **Register exceptions** with a reason, owner and expiry in the tool's mute file.

## Decisions

- Internet-exposed data found: close access immediately, then use access logs to decide whether it is a breach. Do not delete the resource, which destroys the evidence.
- Unknown resource with no owner: tag, stop or restrict it for two weeks, then remove. Stopping reveals owners faster than email.
- Thousands of low findings: fix at the template or organisation level or accept as a class.

## Pitfalls

- **Pass percentage as the goal.** One public database and 98% compliance is a failing audit.
- **Resource policies are missed by identity reviews.** KMS keys, SQS queues, Lambda functions, ECR repositories and Secrets Manager secrets can each grant outside access. IAM Access Analyzer with the organisation as the zone of trust lists them.
- **CloudTrail event history is not a trail.** It keeps 90 days of management events and never contains S3 object reads.
- **The management account is not bound by service control policies.** Keep workloads out of it.
- **Closing a security group rule leaves tracked connections open** until they time out.
- **Remediating by console** makes the next Terraform apply reopen it.

## Verify

- From outside the organisation, with no credentials, request each previously public resource and receive a denial.
- Try to stop the trail and to create a public bucket with an administrator in a member account; both are blocked.
- Rerun the scan after a month and compare findings by resource, watching for returns.

## References

- [AWS Security Reference Architecture](https://docs.aws.amazon.com/prescriptive-guidance/latest/security-reference-architecture/welcome.html)
- [IAM Access Analyzer](https://docs.aws.amazon.com/IAM/latest/UserGuide/what-is-access-analyzer.html)
- [Prowler documentation](https://docs.prowler.com/)
- [CIS Benchmarks](https://www.cisecurity.org/cis-benchmarks)
