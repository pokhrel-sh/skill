---
name: structure-aws-multi-account-organizations
description: Structure AWS accounts, organizational units and guardrail policies (SCPs, RCPs, declarative policies) with AWS Organizations. Use when everything runs in one account, when starting a landing zone or Control Tower, when an SCP locked people out or had no effect, or when separating prod, security and log accounts.
license: MIT
metadata:
  subcategory: aws
  technologies: aws, aws organizations, control tower
  stage: design
  level: staff
  environment: aws organization
  tools: aws cli, terraform, iam identity center
  outputs: ou layout, guardrail policies, account vending process
  related: design-aws-iam-least-privilege, tag-and-allocate-cloud-spend, design-azure-landing-zones-and-networking, design-gcp-iam-and-resource-hierarchy
  version: '1.0'
  provenance: original
---

# Structure AWS multi-account organizations

End state: accounts are the blast-radius and quota boundary, the management account runs no workloads, and a few guardrails apply by organizational unit rather than by account.

## Workflow

1. **Empty the management account.** SCPs and RCPs never restrict it. Delegate administration of GuardDuty, Security Hub, Config and Identity Center to member accounts.
2. **Create the foundation accounts first**: log archive, security tooling, network. Send an organization-wide CloudTrail to the log archive before any workload account exists.
3. **Group by policy, not by org chart.** A starting set is Security, Infrastructure, Workloads/Prod, Workloads/NonProd, Sandbox, Suspended and PolicyStaging. Teams reorganise; the difference between prod and sandbox does not. Nesting stops at five levels below the root, and two are usually enough.
4. **Give each workload an account per environment.** Lambda concurrency, API throttles and VPC limits are then no longer shared with a neighbour's load test.
5. **Pick the right policy type.**

   | Goal | Use |
   |---|---|
   | Limit what your principals can do | SCP |
   | Stop outsiders using your buckets, keys and queues | RCP on `aws:PrincipalOrgID`, with an exception for AWS service principals |
   | Fix a service setting, such as IMDSv2 or no public AMIs | Declarative policy: enforced in the service itself, so new APIs cannot bypass it |

6. **Start with four SCPs**: deny leaving the organization, deny disabling CloudTrail/GuardDuty/Config, deny unused Regions, deny root actions. Put global services (IAM, Route 53, CloudFront, Support, Organizations) in the `NotAction` of the Region deny, because their calls are signed for us-east-1.
7. **Centralise root access** and remove root credentials from member accounts, so there is no root password or MFA device to look after per account.
8. **Automate account creation** through Control Tower Account Factory or Terraform. Raise the quota early: a new organization defaults to 10 accounts.

## Pitfalls

- **Detaching `FullAWSAccess` anywhere on the path denies everything below it.** An SCP `Allow` must exist at every level from the root to the account. Keep the default attached and add denies.
- **SCPs grant nothing.** An allowed action still needs an IAM policy.
- **Service-linked roles ignore SCPs**, so some activity continues in a "denied" Region.
- **An SCP does not stop outsiders** whom a bucket policy admits, because it binds your principals only. That gap is the reason RCPs exist.
- **Accounts are slow to discard.** A created account must be 4 days old before it can be removed, and closures are throttled. Recycle sandboxes instead of closing them.
- **Policy quotas are hard**: 10 SCPs per root, OU or account, and 10,240 characters each. Combine statements before adding documents.

## Verify

- Move a test account into PolicyStaging, attach the new SCP there, and run the real deployment pipeline against it before promoting the policy.
- From a member account administrator, attempt `cloudtrail:StopLogging`. The error names a service control policy.
- `aws organizations list-policies-for-target --target-id "$OU_ID" --filter SERVICE_CONTROL_POLICY` matches what is in version control.
- Confirm that a break-glass role exists, is exempted by name where needed, and alerts when it is used.

## Rollback

Keep the detach command for each SCP in the change record and run it from the management account, which the policy cannot lock out.

## References

- [SCP evaluation](https://docs.aws.amazon.com/organizations/latest/userguide/orgs_manage_policies_scps_evaluation.html)
- [Resource control policies](https://docs.aws.amazon.com/organizations/latest/userguide/orgs_manage_policies_rcps.html)
- [Organizations quotas](https://docs.aws.amazon.com/organizations/latest/userguide/orgs_reference_limits.html)
- [Centralized root access](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_root-enable-root-access.html)
