---
name: generate-and-consume-sboms
description: Produce accurate SBOMs at build time, attach them to artifacts and use them to answer which releases contain a vulnerable package. Use when a customer or regulator asks for an SBOM, a new CVE raises "are we affected", scanners disagree, or an SBOM misses statically linked or vendored code. Not for deciding which findings to fix; see triage-dependency-vulnerabilities.
license: MIT
metadata:
  subcategory: supply-chain
  technologies: syft, grype, cyclonedx, spdx
  stage: release
  level: mid
  environment: ci
  tools: syft, grype, docker buildx, jq
  outputs: SBOM per release, storage and query process, VEX statements
  related: triage-dependency-vulnerabilities, sign-artifacts-with-sigstore, reach-slsa-build-levels, audit-software-license-compliance, shrink-container-images
  version: '1.0'
  provenance: original
---

# Generate and consume SBOMs

End state: each shipped digest has one SBOM bound to it, and "where do we run package X below version Y" is a query rather than a project.

## Decisions

| Scan point | Sees | Misses |
|---|---|---|
| Source tree and lockfiles | Declared and transitive dependencies, licences | Base image packages, anything downloaded in the build |
| Final image | OS packages, installed language packages, Go build info | Packages compiled into stripped C or Rust binaries, copied `.so` files without package metadata |
| During the build | Both, with the compile stage | Needs builder support |

For containers, generate from the final image and add the build stage when you compile native code. For shipped firmware or desktop binaries, the build system is the only trustworthy source.

*Format*: CycloneDX suits security tools and VEX; SPDX suits licence exchange and is what many procurement forms name. Syft can write both in one run, so do not convert between them.

## Workflow

1. **Generate in the release pipeline from the digest you ship**, not from a tag:

   ```bash
   syft "registry:$REPO@$DIGEST" -o cyclonedx-json=sbom.cdx.json -o spdx-json=sbom.spdx.json
   ```

2. **With BuildKit**, `docker buildx build --sbom=true --push` attaches one per platform. By default it scans only the final stage; set `ARG BUILDKIT_SBOM_SCAN_STAGE=true` inside the compile stage to include it.
3. **Check completeness against known content.** Pick five components you know are inside, including one native library and one vendored package, and look for them. Add what is missing through a hand-maintained component list merged in CI.
4. **Bind it to the artifact** as a signed attestation, so that nobody can swap it. Send only the SBOM a customer needs, as internal package names can disclose architecture.
5. **Store centrally**, indexed by digest, version and deployment. The question during an incident concerns what is *running*, so join it with the digests in your clusters.
6. **Rescan stored SBOMs daily**: `grype sbom:sbom.cdx.json`. New CVEs appear against old, unchanged releases.
7. **Record non-exploitability as VEX** with a justification, so the same finding is not investigated again in every release.

## Pitfalls

- **A clean scan may be an empty SBOM.** An unsupported base distribution or `scratch` image gives zero packages and therefore zero vulnerabilities. Fail CI when the component count is under a floor.
- **Backported fixes cause false positives.** Debian and Red Hat fix CVEs without raising the upstream version. Matching needs the distribution in the SBOM; generic CPE matching reports them as vulnerable.
- **Development dependencies inflate results** when scanning a repository instead of the build output.
- **A multi-architecture tag has a different SBOM for each platform.** Native packages differ, so scan each one.
- **The version field is often `UNKNOWN` or `(devel)`** for your own modules. Set it at build time, or queries for affected releases skip your own code.
- **Regulation**: the EU Cyber Resilience Act makes an SBOM in a machine-readable format part of the technical documentation, covering at least top-level dependencies, with the main obligations from 11 December 2027. Ask counsel whether your product is in scope.

## Verify

- Choose a package and version at random. Produce the list of affected running deployments in less than 10 minutes.
- Add a known vulnerable package to a test image. It appears in the SBOM and in the scan.
- `jq '.components | length' sbom.cdx.json` stays within the expected range between releases; a sudden drop blocks the release.
- Validate against the schema using the format's official tool before sending it outside the company.

## References

- [CycloneDX specification overview](https://cyclonedx.org/specification/overview/)
- [SPDX specifications](https://spdx.dev/use/specifications/)
- [BuildKit SBOM attestations](https://docs.docker.com/build/metadata/attestations/sbom/)
- [Syft](https://github.com/anchore/syft)
