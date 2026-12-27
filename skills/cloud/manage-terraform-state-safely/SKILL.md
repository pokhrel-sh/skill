---
name: manage-terraform-state-safely
description: Store, lock, split, repair and restore Terraform state without losing resources or leaking secrets. Use on "Error acquiring the state lock", "state data in S3 does not have the expected content", lost or corrupted state, DynamoDB locking deprecation warnings, or when moving resources between state files or backends.
license: MIT
metadata:
  subcategory: terraform
  technologies: terraform, aws, s3
  stage: operate
  level: senior
  environment: any
  tools: terraform, aws cli
  outputs: backend configuration, state migration plan, recovery runbook
  related: structure-terraform-modules, detect-and-reconcile-infrastructure-drift, import-existing-infrastructure-into-terraform, manage-cloud-secrets-and-rotation
  version: '1.0'
  provenance: original
---

# Manage Terraform state safely

End state: remote, versioned, encrypted state with working locks, few people able to read it, and a restore you have practised.

## Workflow

1. **Configure the backend.** S3-native locking has been generally available since Terraform 1.11, and the DynamoDB arguments are deprecated:

   ```hcl
   terraform {
     backend "s3" {
       bucket       = "example-tf-state"
       key          = "network/prod.tfstate"
       region       = "eu-west-1"
       encrypt      = true
       use_lockfile = true
     }
   }
   ```

2. **Move off DynamoDB in two releases.** Set `use_lockfile` *and* `dynamodb_table` together until every pipeline and laptop runs 1.11 or later, then drop the table argument. Switching at once lets an old client and a new one each hold "the" lock.
3. **Grant the lock file its own permissions**: `s3:GetObject`, `s3:PutObject` and `s3:DeleteObject` on the key plus `.tflock`. A role that can write state but not delete the lock leaves it behind after every run.
4. **Turn on bucket versioning.** It is the only undo.
5. **Restrict readers.** State holds passwords and private keys in plain text whether or not they are marked `sensitive`, and so do saved plan files. For new secrets, use `ephemeral` resources with write-only arguments (1.11 or later), which are never stored.
6. **Split a state** with `removed { from = ... lifecycle { destroy = false } }` in the old configuration and `import` blocks in the new one. Apply the removal first, then the import. Both appear in review, unlike `terraform state mv`.

## Unlocking and recovery

1. Read the lock message: who, which operation, when. Check that the named CI job or person has stopped. An apply that is still running keeps changing infrastructure after you unlock.
2. `terraform force-unlock "$LOCK_ID"`, then `terraform plan` before anything else.
3. For a bad state, download the last good version. `terraform state push` rejects a lower `serial` or a different `lineage`; raise `serial` above the current one instead of using `-force`, so the lineage check still protects you from pushing the wrong file.
4. Plan with refresh. Resources created after that version show as additions; import them rather than applying.

If the apply failed to upload, look for `errored.tfstate` in the working directory. It is the newest truth, and an ephemeral CI runner deletes it unless you save it as an artifact.

## Pitfalls

- **`terraform init -reconfigure` abandons the old state; `-migrate-state` copies it.** Answering the prompt with the wrong flag gives an empty state and a plan to create everything again.
- **`terraform_remote_state` gives consumers the whole file**, not only the outputs they use. Publish shared values to a parameter store instead.
- **`-lock=false` in a pipeline "to fix flakiness"** removes the only guard against concurrent writes. Use `-lock-timeout=5m`.
- **Two root configurations with the same `key`** overwrite each other and each plans to destroy the other's resources. Copying a folder without editing its backend is how it starts.

## Verify

- Run two applies at once. The second waits or fails with the first one's lock details.
- Restore last week's version into a scratch key, point a copy of the configuration at it and confirm a readable plan.
- Try to read the state object as an ordinary developer. It is denied.
- `aws s3api get-bucket-versioning --bucket "$BUCKET"` returns `Enabled`.

## References

- [S3 backend](https://developer.hashicorp.com/terraform/language/backend/s3)
- [Refactor state](https://developer.hashicorp.com/terraform/language/state/refactor)
- [terraform state push](https://developer.hashicorp.com/terraform/cli/commands/state/push)
- [Ephemeral values and write-only arguments](https://developer.hashicorp.com/terraform/language/manage-sensitive-data/ephemeral)
