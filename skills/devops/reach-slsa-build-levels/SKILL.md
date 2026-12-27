---
name: reach-slsa-build-levels
description: Raise build integrity to SLSA Build Level 1, 2 or 3 by generating provenance, isolating the signer and verifying at consumption. Use when a customer or policy asks for SLSA compliance, artifact attestations must be set up, provenance exists but nobody checks it, or a build step can read the signing key. Not for signature mechanics; see sign-artifacts-with-sigstore.
license: MIT
metadata:
  subcategory: supply-chain
  technologies: slsa, github-actions, sigstore
  stage: release
  level: senior
  environment: ci
  tools: gh, cosign
  outputs: provenance attestation, verification gate, evidence per level
  related: sign-artifacts-with-sigstore, make-builds-reproducible, secure-github-actions, build-reusable-github-actions, generate-and-consume-sboms
  version: '1.0'
  provenance: original
---

# Reach SLSA build levels

End state: for each artifact you can show which source, workflow and builder produced it, and the deploy step refuses artifacts whose provenance does not match written expectations.

## Decisions

| Level (SLSA 1.2 build track) | What must be true | Stops |
|---|---|---|
| L1 | Provenance exists and is distributed | Mistakes, such as a release from a laptop or wrong commit |
| L2 | A hosted platform generates and signs it | Changing the artifact after the build |
| L3 | Runs are isolated from each other, and build steps cannot reach the signing material | A malicious step forging provenance |

Target L2 for everything, since it costs a few lines, and L3 for artifacts that others install or that reach production with high privilege. SLSA 1.2 also has a separate Source track; a build level says nothing about code review.

## Workflow

1. **List the artifacts and today's path to each.** Anything built outside CI is L0 whatever else is true. Remove manual paths first.
2. **Generate provenance on the platform.** On GitHub:

   ```yaml
   permissions:
     contents: read
     packages: write
     id-token: write
     attestations: write
     artifact-metadata: write
   steps:
     - id: push
       uses: docker/build-push-action@v7
       with: { push: true, tags: "ghcr.io/ORG/app:${{ github.sha }}" }
     - uses: actions/attest@v4
       with:
         subject-name: ghcr.io/ORG/app
         subject-digest: ${{ steps.push.outputs.digest }}
         push-to-registry: true
   ```

   GitHub documents this as Build Level 2 by itself.
3. **Move build and attestation into a shared reusable workflow** for L3. The caller then cannot insert steps in the job that signs, and the workflow becomes the identity that you verify.
4. **Write expectations for each artifact**: source repository, builder or signer workflow, permitted refs. Without these, verification has nothing to compare with.
5. **Verify where it counts**, at admission or promotion:

   ```bash
   gh attestation verify "oci://ghcr.io/ORG/app@$DIGEST" --repo ORG/app \
     --signer-workflow ORG/build-workflows/.github/workflows/container.yml \
     --deny-self-hosted-runners
   ```

6. **Collect evidence** for auditors: the policy, a passing and a failing verification log, and the platform's documentation of isolation.

## Pitfalls

- **Provenance that nobody verifies gives no protection.** Most programmes stop after step 2. Budget the larger part of the effort for step 5.
- **BuildKit's own attestation is not L2 by itself.** Buildx adds unsigned provenance to images, and whoever can push to the registry can replace it.
- **Verifying only `--owner`** accepts any workflow in any repository of the organisation, including an intern's test.
- **Self-hosted runners usually break the L3 claim**, because state persists between jobs and administrators can tamper with the host. Ephemeral machines are the minimum.
- **Shared caches cross the isolation boundary.** A poisoned cache entry enters a build whose provenance looks perfect. Do not restore caches writable by less trusted workflows in release builds.
- **The digest must be computed by the build.** Hashing a file downloaded from an earlier job attests to whatever that job delivered.
- **Dependencies are outside the claim.** Level 3 on your artifact does not say anything about the packages inside it.

## Verify

- Build the same source on a laptop and push it. The gate refuses it.
- Run the release workflow from a branch outside the permitted refs. It is refused.
- Change one byte of a released file and verify again. It fails on the digest.
- Try to print or use the signing credential from a build step in the L3 setup. Nothing is available there.

## References

- [SLSA 1.2 build track](https://slsa.dev/spec/v1.2/build-track-basics)
- [Verifying artifacts](https://slsa.dev/spec/v1.2/verifying-artifacts)
- [Artifact attestations on GitHub](https://docs.github.com/en/actions/concepts/security/artifact-attestations)
- [actions/attest](https://github.com/actions/attest)
