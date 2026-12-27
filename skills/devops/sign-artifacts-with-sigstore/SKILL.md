---
name: sign-artifacts-with-sigstore
description: Sign container images, binaries and attestations with cosign keyless identities and enforce verification at deploy time. Use when setting up image signing, cosign verify says "no matching signatures" or "no signatures found", migrating from cosign 2 to 3, or admission control should reject unsigned images. Not for build provenance requirements; see reach-slsa-build-levels.
license: MIT
metadata:
  subcategory: supply-chain
  technologies: sigstore, cosign, kubernetes
  stage: release
  level: senior
  environment: ci
  tools: cosign
  outputs: signing step, verification policy, admission enforcement
  related: reach-slsa-build-levels, generate-and-consume-sboms, secure-github-actions, build-multi-architecture-images, rotate-cryptographic-keys
  version: '1.0'
  provenance: original
---

# Sign artifacts with Sigstore

End state: each release digest is signed by a named workflow identity, and a deployment with any other signer, or none, is refused.

## Decisions

| Situation | Signing method |
|---|---|
| CI has an OIDC identity and public transparency is acceptable | Keyless with public Sigstore |
| Private repository names must not become public | Keyless with a private Sigstore deployment, or a KMS key. The public log permanently records the workflow and repository path |
| Air-gapped consumers | KMS key, or bundles verified offline with a distributed trust root |
| GitHub-hosted builds only | `actions/attest` and `gh attestation verify`, which use the same technology with less to operate |

## Workflow

1. **Sign by digest, after the last change to the image.** A tag can move between push and signature:

   ```bash
   cosign sign --yes "$REPO@$DIGEST"
   ```

   The CI job needs `id-token: write` and push access to the registry. For multi-platform images sign the index digest; add `--recursive` if consumers verify per-platform digests.
2. **Write the verification command immediately**, with an exact identity:

   ```bash
   cosign verify "$REPO@$DIGEST" \
     --certificate-oidc-issuer https://token.actions.githubusercontent.com \
     --certificate-identity "https://github.com/ORG/REPO/.github/workflows/release.yml@refs/heads/main"
   ```

3. **For files**, use `cosign sign-blob --bundle app.sigstore.json app.tar.gz` and publish the bundle beside the file. In cosign 3 `--bundle` is required.
4. **Attach statements** such as an SBOM using `cosign attest --type cyclonedx --predicate sbom.cdx.json`. A signature says who, an attestation says what.
5. **Enforce at admission** with Sigstore policy-controller or Kyverno. Begin in warn mode, list images that would be refused, and include third-party images in the policy or mirror and sign them yourself.
6. **Plan the bypass.** Decide who can exempt a namespace during an incident, and alert each time it happens.

## Pitfalls

- **A valid signature by itself means nothing.** Anyone can get a Fulcio certificate. Verification without a specific identity accepts an attacker's signature; an unanchored regex such as `github.com/ORG` also accepts `github.com/ORG-evil`. Anchor it with `^` and `$`.
- **Reusable workflows change the identity.** The certificate names the *called* workflow file, so moving signing into a shared workflow breaks every existing policy.
- **Cosign 3 stores signatures differently.** It writes Sigstore bundles as OCI 1.1 referrers instead of `.sig` tags. Older verifiers may report `no signatures found`; cosign 2 needs `--new-bundle-format`. Upgrade verifiers before signers.
- **Registry clean-up removes signatures.** Rules that delete untagged manifests treat referrers as rubbish. Exclude them, and test after the first run.
- **Copying an image can leave its signature behind.** `docker pull` and `push` do not carry it. Use a tool that copies referrers, and verify at the destination.
- **policy-controller protects only labelled namespaces** (`policy.sigstore.dev/include=true`) by default, so a new namespace is unprotected.
- **Certificates live about ten minutes.** Verification relies on the logged or timestamped signing time, not on today's date, so an expired certificate is normal.

## Verify

- An unsigned image, an image signed by a personal identity and one signed from a feature branch are each refused by the cluster.
- The correctly signed image starts, also after a node loses its image cache.
- Move the tag to another digest. Verification by tag then fails.
- Run the verification from a machine without registry write access and without CI variables.

## References

- [Verifying signatures](https://docs.sigstore.dev/cosign/verifying/verify/)
- [Signing containers](https://docs.sigstore.dev/cosign/signing/signing_with_containers/)
- [Policy controller](https://docs.sigstore.dev/policy-controller/overview/)
- [Cosign changelog](https://github.com/sigstore/cosign/blob/main/CHANGELOG.md)
