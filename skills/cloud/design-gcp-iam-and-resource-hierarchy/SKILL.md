---
name: design-gcp-iam-and-resource-hierarchy
description: Design Google Cloud folders, projects, IAM bindings, service accounts and organization policies. Use when setting up a GCP organization, removing Editor or Owner grants, on "PERMISSION_DENIED" or "Permission iam.serviceAccounts.actAs denied", or when a revoked user can still reach a project. Not for keyless access from outside GCP; see federate-workload-identity-without-static-keys.
license: MIT
metadata:
  subcategory: gcp
  technologies: gcp, iam
  stage: design
  level: senior
  environment: gcp organization
  tools: gcloud, policy intelligence, terraform
  outputs: folder layout, group-based bindings, deny and organization policies
  related: federate-workload-identity-without-static-keys, structure-aws-multi-account-organizations, design-azure-entra-identity-and-rbac, model-rbac-and-abac-authorization
  version: '1.0'
  provenance: original
---

# Design GCP IAM and resource hierarchy

End state: people get access through groups bound at folders, each workload runs as its own service account, and organization policies block the risky defaults.

## Discover

- `gcloud asset search-all-iam-policies --scope="organizations/$ORG_ID" --query='policy:(roles/editor OR roles/owner)'` finds broad grants at every level in one call.
- Check when the organization was created. Those from 3 May 2024 onward enforce a secure baseline (no service account keys, no automatic Editor for default service accounts, domain-restricted sharing). Older ones have none of it unless someone enabled it.

## Workflow

1. **Shape folders around policy differences**: environment first, then team or product. IAM allow policies only add as they descend, so a grant made too high cannot be taken back lower down with a narrower allow.
2. **Use one project per service per environment.** The project is the unit for quota, API enablement and deletion.
3. **Bind roles to groups.** One allow policy holds at most 1,500 principals, of which 250 can be groups. Direct user bindings reach that sooner than expected and leave no review trail.
4. **Create a service account per workload** and attach it explicitly. Compute Engine otherwise picks the default account, which holds Editor in older organizations.
5. **Treat two permissions as privilege escalation**: `iam.serviceAccounts.actAs` (deploy as the account) and `iam.serviceAccounts.getAccessToken` through Token Creator (become the account). Grant both on the single service account, never on the project.
6. **Add deny policies for what nobody should do**, such as deleting projects outside a break-glass group. Deny is evaluated before any allow and overrides Owner:

   ```json
   {
     "displayName": "protect-projects",
     "rules": [{
       "denyRule": {
         "deniedPrincipals": ["principalSet://goog/public:all"],
         "exceptionPrincipals": ["principalSet://goog/group/break-glass@example.com"],
         "deniedPermissions": ["cloudresourcemanager.googleapis.com/projects.delete"]
       }
     }]
   }
   ```

7. **Shrink roles from evidence.** The IAM recommender works on up to 90 days of use. Apply its suggestions to non-production folders first.

## Pitfalls

- **Terraform's `google_project_iam_policy` is authoritative for the whole project.** Applying it removes the Google-managed service agents' bindings and breaks unrelated services. Prefer `google_project_iam_member`, or `_binding` when you own the entire role.
- **Group removal is slow.** Policy edits typically take about 2 minutes and sometimes 7 or more; group membership changes can take hours. To cut someone off now, suspend the account or remove the binding.
- **Deny policies cover a published list of permissions**, not all of them, and use the `service.googleapis.com/resource.verb` spelling. A permission outside the list is rejected at creation.
- **IAM Conditions cannot be attached to Owner, Editor or Viewer.** Replace the basic role first.
- **Domain-restricted sharing also blocks `allUsers`.** A public Cloud Run service or bucket then needs a scoped exception, which surprises teams on newer organizations.

## Verify

- `gcloud policy-intelligence troubleshoot-policy iam "$FULL_RESOURCE_NAME" --principal-email="$EMAIL" --permission="$PERMISSION"` explains the result for one principal, including inherited grants.
- Attempt a project deletion as an Owner who is not in the exception group. It fails on the deny policy.
- `gcloud projects get-iam-policy "$PROJECT"` shows no `user:` members apart from documented exceptions.

## References

- [IAM deny policies](https://docs.cloud.google.com/iam/docs/deny-overview)
- [Secure-by-default organization policies](https://docs.cloud.google.com/resource-manager/docs/secure-by-default-organizations)
- [Service account best practices](https://docs.cloud.google.com/iam/docs/best-practices-service-accounts)
- [Access change propagation](https://docs.cloud.google.com/iam/docs/access-change-propagation)
