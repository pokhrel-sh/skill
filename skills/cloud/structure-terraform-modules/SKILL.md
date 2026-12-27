---
name: structure-terraform-modules
description: Split Terraform code into modules and root configurations with stable interfaces, pinned versions and safe refactoring. Use when copy-pasted environments drift apart, when a refactor plans to destroy and recreate resources, when removing one list item shifts every other one, or on "Module is incompatible with count, for_each, and depends_on".
license: MIT
metadata:
  subcategory: terraform
  technologies: terraform, opentofu
  stage: design
  level: mid
  environment: any
  tools: terraform, tflint
  outputs: module layout, variable contracts, moved blocks
  related: manage-terraform-state-safely, test-terraform-with-plan-policies, import-existing-infrastructure-into-terraform, design-stable-library-apis
  version: '1.0'
  provenance: original
---

# Structure Terraform modules

End state: each root configuration is one unit of change and blast radius, modules carry decisions rather than wrap single resources, and refactors plan zero destroys.

## Discover

- Run `terraform state list | wc -l` and time a plan. Hundreds of resources or a plan of several minutes is a reason to split root configurations, not just files.
- Diff the environment folders. Differences that are intended become variables; accidental ones are bugs to settle before extraction, or the module fossilises them.

## Workflow

1. **Split root configurations by lifecycle and ownership**: network, data stores, then one per service. A daily service deployment should not hold a lock on the VPC, nor be able to delete the database.
2. **Extract a module when it encodes a decision**, such as "our queue with its dead-letter queue, alarm and policy". A module that only passes 40 variables to one resource adds a release process and hides the provider's documentation.
3. **Type the interface.** Use `object()` with `optional(type, default)`, plus `validation` blocks whose messages say what to do. Output objects or IDs callers need, not every attribute.
4. **Keep `provider` blocks out of shared modules.** A module containing one cannot be used with `count`, `for_each` or `depends_on`, and removing it strands its resources without a provider. Declare `configuration_aliases` and let the root pass providers in.
5. **Constrain versions by role.** Shared modules state a minimum (`>= 5.40`). Root configurations pin tightly and commit `.terraform.lock.hcl`.
6. **Key collections with `for_each` on stable names.** With `count`, deleting element 0 renames every later instance and plans replacements.
7. **Refactor with `moved` blocks** in the same change as the rename:

   ```hcl
   moved {
     from = aws_sqs_queue.orders
     to   = module.orders_queue.aws_sqs_queue.this
   }
   ```

   Leave them in published modules for at least one major version, because each consumer upgrades at its own time.

## Pitfalls

- **The lock file covers providers, not modules.** A module constraint such as `~> 2.0` silently picks up a new release at the next `init`. Pin exact module versions or a Git commit in root configurations.
- **CI fails on checksums** when the lock file was created on a laptop with another platform through a mirror. Run `terraform providers lock -platform=linux_amd64 -platform=darwin_arm64`.
- **`depends_on` on a module defers all its data sources to apply.** The plan fills with "known after apply" and may show false replacements. Pass a real output as an input instead.
- **`for_each` keys must be known at plan time.** Keys built from resource IDs fail on the first run only, so the author never sees it in an existing environment.
- **`moved` does not cross state files.** Moving resources to another root configuration needs `removed` and `import` blocks.
- **Workspaces are a poor production boundary.** They share a backend and usually credentials, and the wrong one is selected without any visible sign. Use a directory per environment.

## Verify

- `terraform plan` after a refactor reports `0 to add, 0 to change, 0 to destroy`, with moves listed.
- Instantiate the module twice in an example directory. Name collisions show up there, not in a consumer's plan.
- Upgrade one consumer from the previous module version and read its plan before tagging the release.
- Mark a retired input with `deprecated` (Terraform 1.15 or later) and check that callers see the warning.

## References

- [Providers within modules](https://developer.hashicorp.com/terraform/language/modules/develop/providers)
- [Dependency lock file](https://developer.hashicorp.com/terraform/language/files/dependency-lock)
- [Version constraints](https://developer.hashicorp.com/terraform/language/expressions/version-constraints)
