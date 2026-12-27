---
name: federate-workload-identity-without-static-keys
description: Replace long-lived cloud keys in CI and cross-cloud workloads with OIDC federation to AWS, Google Cloud or Azure. Use when GitHub Actions or GitLab holds access keys or service account JSON, on "Not authorized to perform sts:AssumeRoleWithWebIdentity" or AADSTS700213, or when one cloud must call another. Not for user login; see implement-openid-connect-login.
license: MIT
metadata:
  subcategory: operations
  technologies: oidc, github actions, aws, gcp, azure
  stage: implement
  level: senior
  environment: ci and cloud
  tools: aws cli, gcloud, azure cli
  outputs: identity provider, scoped trust policy, workflow without secrets
  related: secure-github-actions, design-aws-iam-least-privilege, design-gcp-iam-and-resource-hierarchy, manage-cloud-secrets-and-rotation
  version: '1.0'
  provenance: original
---

# Federate workload identity without static keys

End state: no cloud key exists for the workload, the trust names an exact repository and environment, and the old keys are disabled and then deleted.

## Workflow

1. **Print the real claims before writing any trust.** In a throwaway job, request a token and decode its payload to see `iss`, `aud` and `sub`. Guessing the subject format causes most failures.
2. **Check which GitHub subject format applies.** Repositories created after 15 July 2026, or opted in, include immutable IDs:

   ```text
   repo:octo-org/octo-repo:environment:production
   repo:octo-org@123456/octo-repo@456789:environment:production
   ```

   A trust policy copied from an older repository will not match a new one.
3. **AWS**: create the OIDC provider, then a role that tests both audience and subject exactly.

   ```json
   {
     "Version": "2012-10-17",
     "Statement": [{
       "Effect": "Allow",
       "Principal": {"Federated": "arn:aws:iam::111122223333:oidc-provider/token.actions.githubusercontent.com"},
       "Action": "sts:AssumeRoleWithWebIdentity",
       "Condition": {"StringEquals": {
         "token.actions.githubusercontent.com:aud": "sts.amazonaws.com",
         "token.actions.githubusercontent.com:sub": "repo:octo-org/octo-repo:environment:production"
       }}
     }]
   }
   ```

4. **Google Cloud**: create a pool and provider in a dedicated project. Set an attribute condition on numeric `repository_owner_id`; names can be re-registered by someone else. Grant roles to the `principalSet` directly, and use service account impersonation only for APIs that do not accept federated principals.
5. **Azure**: add a federated credential to an app registration or user-assigned managed identity. Issuer, subject and audience must match exactly, and each identity holds at most 20.
6. **In the workflow**, set `permissions: id-token: write` on the deploying job only, and bind that job to a protected environment with required reviewers.
7. **Workloads in AWS that call others** can request a signed JWT from STS with `GetWebIdentityToken`, after outbound federation is enabled for the account.
8. **Remove the old key**: deactivate it, wait two weeks, then delete it. Finish by blocking new ones by policy, such as `iam.managed.disableServiceAccountKeyCreation` in Google Cloud.

## Pitfalls

- **`repo:my-org/*` trusts every repository in the organization**, including one that any member can create.
- **The `:pull_request` subject covers all pull requests.** Give it a read-only plan role, never the deployment role.
- **Using an environment changes the subject.** The branch no longer appears in it, so a policy on `ref:refs/heads/main` stops matching. Restrict branches in the environment's own settings.
- **Shared issuers serve everyone.** GitHub, GitLab.com and HCP Terraform use one issuer for all customers, so a provider without a subject or attribute condition admits strangers.
- **Reusable workflows present the caller's identity.** To trust the shared deployment workflow itself, check `job_workflow_ref`.
- **Tokens and sessions expire separately.** The OIDC token lasts minutes, the AWS session an hour by default. Long jobs should re-authenticate, not lengthen the role's session.
- **`AADSTS700213` means no federated credential matched the subject.** The message prints the subject received; copy it exactly, including case.

## Verify

- Run the job from the intended environment: it succeeds. Run it from a branch and from another repository: both are denied.
- CloudTrail shows `AssumeRoleWithWebIdentity` with the expected subject.
- Search repository and organization secrets for `AWS_SECRET_ACCESS_KEY` and service account JSON. There are none.
- The old key's last-used date has not moved since cutover.

## References

- [GitHub OIDC reference](https://docs.github.com/en/actions/reference/security/oidc)
- [AWS roles for OIDC federation](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_roles_create_for-idp_oidc.html)
- [Google federation for deployment pipelines](https://docs.cloud.google.com/iam/docs/workload-identity-federation-with-deployment-pipelines)
- [Entra federation considerations](https://learn.microsoft.com/en-us/entra/workload-id/workload-identity-federation-considerations)
