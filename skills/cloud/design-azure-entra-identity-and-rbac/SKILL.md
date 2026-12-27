---
name: design-azure-entra-identity-and-rbac
description: Design Azure access with Entra groups, managed identities, Azure RBAC scopes and PIM. Use when removing Owner assignments or client secrets, on AuthorizationFailed, RoleAssignmentLimitExceeded or PrincipalNotFound errors, when a managed identity still gets 403 after a role was granted, or when delegating role assignment safely.
license: MIT
metadata:
  subcategory: azure
  technologies: azure, entra id, azure rbac
  stage: design
  level: senior
  environment: azure tenant
  tools: azure cli, bicep, microsoft graph
  outputs: role assignment model, managed identity plan, privileged access policy
  related: design-azure-landing-zones-and-networking, federate-workload-identity-without-static-keys, design-gcp-iam-and-resource-hierarchy, manage-cloud-secrets-and-rotation
  version: '1.0'
  provenance: original
---

# Design Azure Entra identity and RBAC

End state: humans hold standing read access and activate the rest through PIM, workloads use managed identities, and no path to data avoids the role model.

## Discover

- `az role assignment list --all --query "[?roleDefinitionName=='Owner' || roleDefinitionName=='User Access Administrator']" -o table`, then repeat at management group scope, which `--all` within a subscription does not list.
- Find storage accounts, Cosmos DB and similar services that still accept keys. Contributor can read those keys, so it means full data access there.

## Workflow

1. **Know which system a role lives in.** Entra roles govern the directory; Azure RBAC governs resources. A Global Administrator has no resource access by default but can elevate to User Access Administrator at the root scope. Alert on that event and remove the assignment after use.
2. **Assign to groups at the highest scope that is still correct**, normally a landing zone's subscription. A subscription holds up to 5,000 assignments, and per-resource assignments to individuals are what exhausts it.
3. **Separate control plane from data plane.** `Contributor` cannot read blobs through Entra authorization; `Storage Blob Data Reader` can. Grant the data role explicitly.
4. **Close the key bypass** by setting `AllowSharedKeyAccess` to false once logs show no shared-key requests. Without this step, data roles are advisory.
5. **Prefer user-assigned managed identities** when resources are replaced often or many share one job. You can grant access before the resource exists, and blue/green swaps keep their rights. A system-assigned identity disappears with its resource and leaves an "Identity not found" assignment behind.
6. **Delegate assignment with conditions.** Give platform teams `Role Based Access Control Administrator`, constrained to a list of roles and principal types, instead of Owner.
7. **Make privileged roles eligible in PIM**, with approval for Owner. Keep two break-glass accounts outside Conditional Access and alarm on any sign-in.

## Pitfalls

- **Managed identity tokens are cached for about 24 hours per resource.** Changes to a managed identity's *group* membership can therefore take hours, and you cannot force a refresh. Assign roles directly to the identity when timing matters.
- **Direct role changes take up to 10 minutes**; data-plane roles assigned at a management group can take hours. Wait before stacking further grants.
- **Automation fails with `PrincipalNotFound`** right after creating an identity, because of replication delay. Set `principalType: 'ServicePrincipal'` on the assignment.
- **Role assignment names are GUIDs.** Derive them with `guid(scope, principalId, roleId)`, or each redeployment attempts a duplicate and fails.
- **Custom roles with `DataActions` cannot be assigned at a management group.** Assign them per subscription.
- **Resource locks do not protect data.** `CanNotDelete` on a storage account still lets a data owner delete every blob.
- **Conditional Access for workload identities skips managed identities**, and covers only single-tenant service principals with the matching licence.

## Verify

- As a Contributor without a data role, run `az storage blob list --auth-mode login`. It is denied, and `--auth-mode key` fails too.
- `az role assignment list --assignee "$OBJECT_ID" --all --include-inherited` shows only what the design names.
- Activate a PIM role and confirm that it expires by itself.
- List app registrations that still hold client secrets. The number falls each quarter.

## References

- [Troubleshoot Azure RBAC](https://learn.microsoft.com/en-us/azure/role-based-access-control/troubleshooting)
- [Managed identity recommendations](https://learn.microsoft.com/en-us/entra/identity/managed-identities-azure-resources/managed-identity-best-practice-recommendations)
- [Delegate role assignment with conditions](https://learn.microsoft.com/en-us/azure/role-based-access-control/delegate-role-assignments-overview)
- [Prevent shared key authorization](https://learn.microsoft.com/en-us/azure/storage/common/shared-key-authorization-prevent)
