---
name: manage-cloud-secrets-and-rotation
description: Store application secrets in a cloud secret manager and rotate them without breaking running services. Use when secrets sit in env files, CI variables or Terraform state, when a rotation caused login failures, when setting up AWS Secrets Manager, Google Secret Manager or Azure Key Vault, or when an app keeps using the old password. Not for encryption keys; see rotate-cryptographic-keys.
license: MIT
metadata:
  subcategory: operations
  technologies: aws, gcp, azure, secrets manager, key vault
  stage: operate
  level: mid
  environment: cloud
  tools: cloud cli, terraform
  outputs: secret inventory, access policy, rotation procedure with overlap
  related: rotate-cryptographic-keys, federate-workload-identity-without-static-keys, respond-to-leaked-cloud-credentials, remove-leaked-secrets-from-repositories
  version: '1.0'
  provenance: original
---

# Manage cloud secrets and rotation

End state: each secret has an owner, one storage place and a rotation that has run in production, and old and new values both work during the changeover.

## Workflow

1. **Remove the secret if you can.** Workload identity, IAM database authentication and managed identities need no rotation. Store only what remains.
2. **Inventory consumers before rotating.** Read access logs for the secret for a full month. The cron job nobody mentioned is the one that breaks.
3. **Grant read per secret, per workload.** A wildcard on the secret store makes every service as sensitive as the most sensitive one.
4. **Keep values out of Terraform state.** Create the secret container in code and write the value elsewhere, or use write-only arguments (Terraform 1.11 or later).
5. **Rotate with overlap.**

   | Credential | Method |
   |---|---|
   | Database user | Two alternating users: change the idle one, then switch |
   | API key where two can be active | Create the second, deploy, confirm the first is unused, revoke |
   | Only one can exist | Short maintenance step, with clients that refetch and retry on authentication failure |

6. **Make applications refetch.** Cache for minutes, and on an authentication error refresh once and retry. This single behaviour prevents most rotation incidents.
7. **Know how each platform delivers a new value:**

   | Platform | New value arrives |
   |---|---|
   | ECS injected secret | Only in new tasks; force a deployment |
   | Cloud Run environment variable | At instance start. A mounted volume reads the current version |
   | Container Apps with unversioned Key Vault URI | Within about 30 minutes, with a restart |
   | App Service Key Vault reference | Within 24 hours, or at a configuration change |
   | AWS caching client library | At the refresh interval, 1 hour by default |

## Pitfalls

- **Single-user rotation leaves a gap.** Between changing the password and clients refetching it, new connections fail. With a one-hour cache this lasts an hour. Alternating users closes the gap.
- **Alternating users needs a superuser secret**, and objects created by one user are owned by it. Grant through a shared role.
- **Google Secret Manager does not rotate anything.** Its schedule publishes `SECRET_ROTATE` to Pub/Sub; without your subscriber, nothing changes and no error appears.
- **`latest` cannot be rolled back with a deployment.** Google recommends pinning version numbers and releasing the change like code.
- **Rotation functions in a private subnet** need a route both to the database and to the secret service. Otherwise they stall at the first step, leaving a version labelled `AWSPENDING` that blocks later attempts.
- **Deleted names stay reserved** during the recovery window: at least 7 days in AWS unless forced, 7 to 90 in Key Vault. Recreating the stack fails with a conflict.
- **Environment variables leak** through crash reports, child processes and debug endpoints. Prefer files or direct fetches for the most sensitive values.

## Verify

- Trigger a rotation by hand at midday with traffic running and count authentication errors. Do it in staging, then in production, before trusting a schedule.
- Kill the rotation halfway. The current credential still works.
- After revoking the old value, watch for failures for one full business cycle.
- Alarm on failed rotations and on secrets older than their policy.

## Rollback

Keep the previous version enabled until consumers are confirmed. In AWS, move the `AWSCURRENT` label back with `update-secret-version-stage`, which helps only if the target system still accepts that value.

## References

- [Secrets Manager rotation strategies](https://docs.aws.amazon.com/secretsmanager/latest/userguide/rotation-strategy.html)
- [Secrets Manager rotation functions](https://docs.aws.amazon.com/secretsmanager/latest/userguide/rotate-secrets_lambda-functions.html)
- [Google Secret Manager best practices](https://docs.cloud.google.com/secret-manager/docs/best-practices)
- [Key Vault references in App Service](https://learn.microsoft.com/en-us/azure/app-service/app-service-key-vault-references)
