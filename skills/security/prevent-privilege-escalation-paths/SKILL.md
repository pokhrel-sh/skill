---
name: prevent-privilege-escalation-paths
description: Find and cut chains by which a limited identity can become an administrator across cloud IAM, Kubernetes RBAC, CI pipelines and application roles. Use when a role has iam:PassRole or wildcard IAM actions, a service account can create pods or read secrets, users can edit their own role, or least-privilege policies pass review yet still feel risky. Not for writing a single policy; see design-aws-iam-least-privilege.
license: MIT
metadata:
  subcategory: access
  technologies: aws, kubernetes, iam
  stage: discover
  level: senior
  environment: cloud, kubernetes
  tools: aws cli, kubectl
  outputs: escalation path list, policy changes, preventive guardrails
  related: design-aws-iam-least-privilege, manage-kubernetes-rbac-and-pod-security, secure-github-actions, audit-cloud-security-posture, find-broken-object-level-authorization
  version: '1.0'
  provenance: original
---

# Prevent privilege escalation paths

End state: a written list of every non-admin principal that can reach admin in any number of steps, shrunk to the ones you chose to accept, with a guardrail that stops new ones appearing.

## Workflow

Use read-only access and stay inside accounts you are authorised to assess. Reasoning over policies is enough; there is no need to perform an escalation.

1. **Name the crown roles**: organisation admin, production deployer, cluster-admin, billing, the identity provider's administrators.
2. **Treat these as "can become", not "can do"**:

   | Permission | Why it is equivalent to more |
   |---|---|
   | `iam:PassRole` plus creating compute (Lambda, EC2, ECS, Glue) | Runs code as the passed role |
   | `iam:CreatePolicyVersion`, `iam:AttachRolePolicy`, `iam:PutRolePolicy` | Rewrites its own limits |
   | `iam:UpdateAssumeRolePolicy` | Lets itself into another role |
   | `lambda:UpdateFunctionCode` on a privileged function | Inherits that role without PassRole |
   | Kubernetes `create pods` in a namespace | Mounts any service account or secret there |
   | Kubernetes `escalate`, `bind`, `impersonate` | Bypass the RBAC escalation check |
   | Kubernetes `get` on `nodes/proxy` | Executes commands in any container on the node |
   | Push to a branch that CI deploys | Holds whatever the pipeline holds |

3. **Build edges between principals** including trust policies, instance access (`ssm:StartSession`), readable secret stores and Terraform state files. Then search for paths into the crown roles.
4. **Cut the edge with the fewest legitimate users.** Scope `iam:PassRole` to named role ARNs with an `iam:PassedToService` condition; move privileged workloads to their own namespace or account.
5. **Install guardrails**: a permissions boundary required on every role that developers create, enforced with the `iam:PermissionsBoundary` condition key, and an SCP protecting the boundary policy itself.
6. **Gate policy changes in CI**:

   ```bash
   aws accessanalyzer check-no-new-access \
     --existing-policy-document file://old.json \
     --new-policy-document file://new.json \
     --policy-type IDENTITY_POLICY
   kubectl auth can-i --list -n "$NS" --as="system:serviceaccount:$NS:$SA"
   ```

7. **Repeat for the application**: who can grant roles, can they grant one above their own, and does the profile update accept a `role` field?

## Decisions

- Path needs approval from a second person at some step: record as accepted with the approver control named.
- Path exists only through a break-glass role: keep it, alert on every use.
- Monitoring agent asks for `nodes/proxy`: grant `nodes/metrics` and `nodes/stats` instead.

## Pitfalls

- **Kubernetes `list` or `watch` on secrets returns their contents**, so denying `get` alone hides nothing.
- **A trust policy naming an account root** (`arn:aws:iam::ACCOUNT:root`) delegates to every principal there with `sts:AssumeRole`, not just the root user.
- **Deny lists written per action** miss new services. Boundaries expressed as maximum allowed actions age better.
- **`simulate-principal-policy` is a hint.** Its results can differ from live evaluation, particularly around organisation and resource policies.

## Verify

- For each cut path, attempt only the first step with a disposable test principal and get `AccessDenied`.
- Rerun the graph after the change; the count of non-admin principals with a path drops and is tracked monthly.
- Open a pull request that adds a wildcard `iam:PassRole`; the pipeline rejects it.

## References

- [AWS: granting permission to pass a role](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_roles_use_passrole.html)
- [Kubernetes RBAC good practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/)
- [Kubelet authorization and nodes/proxy](https://kubernetes.io/docs/reference/access-authn-authz/kubelet-authn-authz/)
- [IAM permissions boundaries](https://docs.aws.amazon.com/IAM/latest/UserGuide/access_policies_boundaries.html)
