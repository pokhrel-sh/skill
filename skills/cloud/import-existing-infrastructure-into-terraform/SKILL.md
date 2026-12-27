---
name: import-existing-infrastructure-into-terraform
description: Bring cloud resources created by hand or by another tool under Terraform with import blocks, bulk discovery and generated configuration. Use when adopting Terraform for a running account, when click-ops resources must be codified, on "Cannot import non-existent remote object", or when an import plans a replacement.
license: MIT
metadata:
  subcategory: terraform
  technologies: terraform
  stage: migrate
  level: mid
  environment: any
  tools: terraform, cloud cli
  outputs: import blocks, resource configuration, clean plan
  related: manage-terraform-state-safely, detect-and-reconcile-infrastructure-drift, structure-terraform-modules
  version: '1.0'
  provenance: original
---

# Import existing infrastructure into Terraform

End state: the live resource is unchanged, its configuration is readable, and the plan that adopts it shows imports and nothing else.

## Workflow

1. **Rank what to import.** Start with resources that are risky and rarely change, such as networks, DNS, IAM and databases. Leave alone what is cheaper to rebuild, and what another tool owns: importing a CloudFormation-managed or autoscaler-created resource gives it two masters.
2. **Freeze manual changes** to the chosen set, or the generated configuration is out of date before review.
3. **Discover in bulk** where the provider supports list resources (Terraform 1.14 or later). Put this in a file ending `.tfquery.hcl`:

   ```hcl
   list "aws_instance" "prod" {
     provider = aws
     limit    = 500
     config {
       filter {
         name   = "tag:Environment"
         values = ["prod"]
       }
     }
   }
   ```

   Then run `terraform query -generate-config-out=found.tf`. The default limit is 100 results per list, so an unqualified query on a large account looks complete and is not.
4. **For individual resources write import blocks** (1.5 or later; `for_each` from 1.7):

   ```hcl
   import {
     to = aws_s3_bucket.assets
     id = "example-assets"
   }
   ```

   `terraform plan -generate-config-out=generated.tf` writes a first draft. The file must not exist yet.
5. **Clean the draft.** Remove attributes that equal the provider's default and computed values, replace literal ARNs with references, and use `for_each` for families. Unedited generated code is a snapshot, not configuration.
6. **Iterate until the plan reads `N to import, 0 to add, 0 to change, 0 to destroy`.** Change the code, never the resource. Settle deliberate improvements in a later change.
7. **Add `prevent_destroy`** to stateful resources before the first apply. From then on, deleting a block means deleting the real thing.

## Pitfalls

- **One console object is several Terraform resources.** An S3 bucket has separate resources for policy, versioning, encryption and lifecycle. Import only the bucket and the rest stays unmanaged with no warning.
- **Import ID formats vary by resource type**: a name, an ARN, or `parent/child`. The last section of each provider documentation page gives it. "Cannot import non-existent remote object" often means the wrong format or Region, not a missing resource.
- **`must be replaced` on an import is a stop sign.** Usually an immutable argument was left out or has different case. Applying would destroy production.
- **Secrets are not readable.** Database passwords come back empty, and setting one in code changes it. Use a write-only argument or `ignore_changes`, and note why.
- **Import blocks inside child modules need 1.16.** Earlier versions accept them only in the root, with the module path in `to`.
- **The CLI command `terraform import` writes state immediately**, without a plan to review. Prefer blocks for anything shared.

## Verify

- After applying, a second `terraform plan -detailed-exitcode` exits 0.
- The cloud audit log shows only read calls from the Terraform role during the import apply.
- Change a harmless tag through code and see it in the console. This proves the state points at the real object.
- Compare the count of discovered IDs with the cloud's own inventory for that type.

## Rollback

Nothing real changed, so undo by removing the resource from state: use a `removed` block with `destroy = false`. Never delete the resource block alone, because that plans a destroy.

## References

- [Import block](https://developer.hashicorp.com/terraform/language/block/import)
- [Import resources in bulk](https://developer.hashicorp.com/terraform/language/import/bulk)
- [Generate configuration](https://developer.hashicorp.com/terraform/language/import/generating-configuration)
