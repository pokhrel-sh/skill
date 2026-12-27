---
name: respond-to-leaked-cloud-credentials
description: Contain and investigate a leaked or stolen AWS, Google Cloud or Azure credential in the right order, including sessions that outlive the key. Use when a key is pushed to a public repository, when AWS attaches AWSCompromisedKeyQuarantine, when unknown instances or IAM users appear, or when a laptop or CI secret store is compromised. Not for cleaning git history; see remove-leaked-secrets-from-repositories.
license: MIT
metadata:
  subcategory: operations
  technologies: aws, gcp, azure, iam
  stage: operate
  level: senior
  environment: cloud
  tools: aws cli, gcloud, azure cli, cloudtrail
  outputs: contained credential, activity timeline, eradication checklist
  related: investigate-security-incidents, remove-leaked-secrets-from-repositories, preserve-forensic-evidence, federate-workload-identity-without-static-keys
  version: '1.0'
  provenance: original
---

# Respond to leaked cloud credentials

End state: the credential and everything derived from it are dead, every action it took is accounted for, and nothing the attacker created remains. Work only on accounts you are authorised to administer.

## Workflow

### First 15 minutes: contain

1. **Assume it was used.** Public repositories are scanned within minutes. Deleting the commit or making the repository private changes nothing.
2. **Identify it** without using it: `aws sts get-access-key-info --access-key-id "$KEY_ID"` returns the account.
3. **Deactivate, do not delete.** Deactivation is reversible if production breaks, and keeps the key's metadata for the investigation:

   ```bash
   aws iam update-access-key --user-name "$IAM_USER" --access-key-id "$KEY_ID" --status Inactive
   aws iam put-user-policy --user-name "$IAM_USER" --policy-name IncidentDenyAll \
     --policy-document '{"Version":"2012-10-17","Statement":[{"Effect":"Deny","Action":"*","Resource":"*"}]}'
   ```

   The deny policy matters. Temporary sessions already issued to the user survive deactivation of the key.
4. **Revoke role sessions** the key could have assumed. The console's "Revoke active sessions" attaches a deny for tokens issued before now (`aws:TokenIssueTime`). Legitimate workloads must fetch new credentials.
5. **Other clouds:**

   | Credential | Action | Remaining exposure |
   |---|---|---|
   | Google service account key | Disable the key, then use a deny policy on the account or disable it | Issued tokens cannot be revoked and last up to 60 minutes, or 12 hours if extended |
   | Entra client secret | Remove the secret, disable the service principal | Access tokens last 60-90 minutes by default |
   | Azure storage SAS | Rotate the signing account key, or revoke user delegation keys | Every other SAS on that key breaks too |

### Next hours: scope

6. **Build a timeline** from the audit log in *every* Region, filtered by access key ID, then by each role session it created. Follow chains: a role assumed by a role has a new key ID.
7. **Look for persistence**: new users, access keys, login profiles, changed role trust policies, identity providers, Lambda functions, EC2 key pairs, startup scripts, shared snapshots, and accounts invited to the organization.
8. **Look for cost and data**: GPU instances in unused Regions, Bedrock or SES use, object reads, snapshot copies.
9. **Rotate what it could read.** If the key could read a secret store, those secrets are leaked as well.

### Then: recover

10. Remove attacker resources after preserving evidence, open a provider support case about charges, and replace the static key with federation.

## Pitfalls

- **The AWS quarantine policy is not containment.** It denies a list of commonly abused actions and leaves others, including many reads. The key is still active.
- **An empty result may be a missing log.** S3 object reads appear only if data events were on beforehand, and Event history covers 90 days of management events per Region.
- **Root sessions cannot be restricted by policy.** For a root leak, delete the key, change the password and MFA, and contact AWS.
- **Rotating before containing** gives the attacker the new value if they can read the secret store.
- **Google disables exposed keys automatically** by default since June 2024, but does not promise to detect them.
- **Resource policies can still admit the principal.** Check buckets and queues that name it or allow `*`.

## Verify

- With the leaked key, a harmless call fails. Run it yourself from an isolated host.
- No API call by that key or its sessions appears after containment, allowing for log delay.
- Compare IAM entities with Terraform and explain each extra one.
- Billing for the following week returns to baseline in all Regions.
- Decide with legal counsel whether the data that was reachable triggers notification duties.

## References

- [Disable permissions for temporary credentials](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_credentials_temp_control-access_disable-perms.html)
- [Revoke role sessions](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_roles_use_revoke-sessions.html)
- [Respond to compromised Google Cloud credentials](https://docs.cloud.google.com/docs/security/compromised-credentials)
- [AWS quarantine policy contents](https://docs.aws.amazon.com/aws-managed-policy/latest/reference/AWSCompromisedKeyQuarantineV3.html)
