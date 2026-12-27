---
name: set-artifact-retention-policies
description: Define which build artifacts, container images, packages and debug symbols to keep, and automate cleanup without deleting anything deployed or legally needed. Use when a registry or CI storage bill grows, a rollback fails with "manifest unknown", crash reports cannot be symbolicated, or someone proposes deleting images older than 30 days.
license: MIT
metadata:
  subcategory: retention
  technologies: amazon ecr, github actions, container registries, artifactory
  stage: operate
  level: mid
  environment: ci, cloud
  tools: aws cli, gh, crane
  outputs: retention matrix, cleanup rules, preview evidence, exemption list
  related: reduce-build-cache-storage, sign-artifacts-with-sigstore, define-release-validation-gates, design-data-retention-and-archival, recover-from-failed-deployment
  version: '1.0'
  provenance: original
---

# Set artifact retention policies

End state: every artifact class has an owner, a rule and a reason, everything running or supported is exempt automatically, and cleanup was previewed before it was enabled.

## Workflow

1. **Classify by consequence of loss rather than by file type.**

   | Class | Keep |
   |---|---|
   | Pull request and branch builds | 3 to 14 days |
   | Main branch builds, not released | Last 20 to 50, or 30 days |
   | Releases still deployed or supported | As long as they are supported, plus the rollback window |
   | Debug symbols and source maps | At least as long as any user runs that version; often years for desktop and mobile |
   | SBOMs, signatures, provenance, test evidence for regulated releases | As required by contract or regulation, separate from the binary |

2. **Build the exemption list from reality.** Collect digests from running clusters, serverless functions, task definitions, Helm values, autoscaling templates and disaster-recovery regions. An old image that a service has used unchanged for 200 days is the one an age rule deletes; the outage arrives later, when a node is replaced and cannot pull it.
3. **Make classes visible in names.** Prefix tags (`pr-123`, `main-SHA`, `v1.4.2`) or use separate repositories, because cleanup rules match on tags and prefixes. Releases get immutable tags.
4. **Preview.** In ECR run `aws ecr start-lifecycle-policy-preview`, then read `get-lifecycle-policy-preview` and compare its digests with the exemption list. Images expire within 24 hours of matching, and deletion is final unless your rule archives instead.
5. **Enable for one noisy repository**, wait a full release cycle, then extend.
6. **Set short defaults at the source.** GitHub Actions keeps artifacts and logs for 90 days unless told otherwise; put `retention-days: 5` on `upload-artifact` for throwaway output. A changed repository setting applies to new artifacts only.
7. **Run the storage collector.** In a self-hosted registry, deleting a manifest does not free its layers until garbage collection runs, which in the reference implementation requires read-only mode.

## Pitfalls

- **"Delete untagged" breaks multi-architecture images.** The per-platform manifests of an index are untagged by design. Deleting them leaves a tag that pulls on no platform. Resolve every kept index to its children before deleting.
- **Signatures and attestations** are stored as extra tags or referring manifests. Counting rules may delete them or let them use up the "keep last N".
- **Rules evaluated by push time and not by pull time** cannot see use. Where the registry records last pull, use it, and remember that long-running nodes do not pull.
- **Public packages** are other people's dependencies. Deprecate or yank them; removal breaks builds you cannot see.
- **Reproducible builds as an excuse to delete binaries.** Unless you have rebuilt an old release bit for bit from archived inputs, keep the binary.

## Verify

- Resolve each deployed digest against the registry after cleanup, on a schedule, and alert on the first one missing.
- Roll back staging to the oldest release your policy promises, from a node with an empty image cache.
- Symbolicate a crash from the oldest supported version.
- Compare storage cost over two billing periods and confirm that the biggest repository has stopped growing.

## References

- [Amazon ECR lifecycle policies](https://docs.aws.amazon.com/AmazonECR/latest/userguide/LifecyclePolicies.html)
- [GitHub Actions retention settings](https://docs.github.com/en/organizations/managing-organization-settings/configuring-the-retention-period-for-github-actions-artifacts-and-logs-in-your-organization)
- [Distribution registry garbage collection](https://distribution.github.io/distribution/about/garbage-collection/)
