---
name: design-aws-iam-least-privilege
description: Write and tighten AWS IAM policies, trust policies and permission boundaries from observed usage without breaking workloads. Use when a role has AdministratorAccess or wildcard actions, when Access Analyzer reports unused access, when developers must create roles safely, or when a policy hits the 6,144 character limit. Not for diagnosing one failing call; see debug-aws-access-denied.
license: MIT
metadata:
  subcategory: aws
  technologies: aws, iam
  stage: design
  level: senior
  environment: aws account
  tools: aws cli, iam access analyzer, cloudtrail
  outputs: scoped policies, permission boundary, ci policy check
  related: debug-aws-access-denied, structure-aws-multi-account-organizations, federate-workload-identity-without-static-keys, prevent-privilege-escalation-paths
  version: '1.0'
  provenance: original
---

# Design AWS IAM least privilege

End state: each workload has its own role, every write action is scoped to named resources, nobody can grant themselves more than they hold, and CI rejects a policy change that widens access.

## Discover

- `aws iam generate-service-last-accessed-details --arn "$ROLE_ARN" --granularity ACTION_LEVEL` shows unused services quickly. Action-level data covers only some services, so silence for an action is not proof that it is unused.
- Look for one role shared by several workloads. Split it first. The union of two access patterns cannot be tightened.
- Search for `iam:PassRole` on `*` and for `NotAction` with `Allow`. Both grant far more than they appear to, and `NotAction` also grants services AWS has not launched yet.

## Workflow

1. **Generate a draft** with Access Analyzer policy generation, which reads up to 90 days of CloudTrail. A quarterly or yearly job sits outside that window, so ask the owner about calendar-driven work.
2. **Fill the known gaps by hand.** The generated policy omits `iam:PassRole`, because CloudTrail does not track it, and gives no action-level detail for data events such as S3 object reads.
3. **Scope PassRole twice**: to the role ARN and to the receiving service.

   ```json
   {
     "Effect": "Allow",
     "Action": "iam:PassRole",
     "Resource": "arn:aws:iam::111122223333:role/orders-task",
     "Condition": {"StringEquals": {"iam:PassedToService": "ecs-tasks.amazonaws.com"}}
   }
   ```

4. **Protect service trust policies against the confused deputy** with `aws:SourceArn` or `aws:SourceAccount`.
5. **Delegate role creation with a boundary.** Allow `iam:CreateRole` and `iam:PutRolePolicy` only when `iam:PermissionsBoundary` equals your boundary ARN. Deny `iam:DeleteRolePermissionsBoundary` and any edit of the boundary policy itself, or the control removes itself.
6. **Roll out by addition, then removal.** Attach the narrow policy next to the broad one, detach the broad one in a quiet period, and keep the re-attach command ready.
7. **Gate changes** with `aws accessanalyzer validate-policy` and `aws accessanalyzer check-no-new-access`, comparing against the deployed version. The new-access check is charged per call, so run it only on changed policies.

## Pitfalls

- **A boundary is not an absolute cap.** Within one account, a resource policy that names the role *session* or an IAM user takes effect despite an implicit deny in the boundary. Put hard limits in an explicit `Deny`.
- **`ForAllValues:` is true when the key is absent.** Add a `Null` test for the key, or an untagged request passes the tag check.
- **Tag-based access moves the privilege to tagging.** Whoever can call `ec2:CreateTags` can grant themselves the resource.
- **Read-only is not harmless.** `lambda:GetFunction` returns a link to the code and shows environment variables; `ssm:GetParameter*` reads secrets.
- **Size limits shape the design**: 6,144 characters per managed policy, 10,240 for all inline policies on a role, 20 managed policies per role by default. Reaching them usually means the role does two jobs.

## Verify

- From the workload's own role, run one call that must work and one that must not. The second fails with an implicit-deny message.
- After removal, watch CloudTrail for `AccessDenied` from that role for a full business cycle, including month end.
- As a delegated developer, try to create a role without the boundary. It fails.

## References

- [IAM Access Analyzer policy generation](https://docs.aws.amazon.com/IAM/latest/UserGuide/access-analyzer-policy-generation.html)
- [Permissions boundaries](https://docs.aws.amazon.com/IAM/latest/UserGuide/access_policies_boundaries.html)
- [IAM and STS quotas](https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_iam-quotas.html)
