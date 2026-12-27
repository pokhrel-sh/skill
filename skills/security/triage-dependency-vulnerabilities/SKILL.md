---
name: triage-dependency-vulnerabilities
description: Turn a long list of dependency and image CVEs into fix, mitigate, defer or not-affected decisions using exploitation evidence, reachability and exposure. Use when npm audit, Dependabot, Trivy or Grype reports hundreds of findings, a build is blocked by a critical CVE with no fix, NVD shows no score, or an auditor asks why something is unpatched. Not for hostile packages; see defend-against-malicious-packages.
license: MIT
metadata:
  subcategory: supply-chain
  technologies: npm, python, go, containers
  stage: maintain
  level: mid
  environment: ci, any
  tools: osv-scanner, govulncheck, trivy
  outputs: ranked findings, VEX statements, remediation deadlines, deferral records
  related: defend-against-malicious-packages, automate-dependency-updates, generate-and-consume-sboms, remediate-reported-vulnerabilities, shrink-container-images
  version: '1.0'
  provenance: original
---

# Triage dependency vulnerabilities

End state: every finding has a decision, a reason that a stranger could check, and a date. The few that can hurt you are fixed in days.

## Workflow

1. **Deduplicate to upgrades.** Group findings by the package bump that clears them. Three hundred rows often collapse to a base-image refresh and four direct dependencies.
2. **Remove what does not ship**: test tools, build stages, packages absent from the runtime image.

   ```bash
   npm audit --omit=dev
   npm ls VULNERABLE_PACKAGE
   osv-scanner scan source -r .
   govulncheck ./...
   ```

   `govulncheck` reports whether your code calls the affected function, which removes much of the noise in Go.
3. **Score the rest on four questions**: Is exploitation known (CISA KEV)? Is the asset exposed to the internet? Can exploitation be automated? Does it give total or partial control? CISA's directive BOD 26-04 uses these for US federal civilian agencies and it is a sound default elsewhere.
4. **Use EPSS to order the remainder.** It estimates probability of exploitation in the next 30 days; it is not severity, and it does not know your configuration.
5. **Decide and record**: upgrade, override, mitigate, defer with expiry, or not affected with a VEX justification such as `vulnerable_code_not_in_execute_path`.
6. **Prevent regrowth** with small automated updates, and a gate that fails only on new, fixable findings above your line.

## Decisions

| Evidence | Action |
|---|---|
| Known exploited and internet-exposed | Emergency change, within days; also check for prior compromise |
| Known exploited, internal only | Next few days to two weeks |
| Reachable, no exploitation, fix available | Normal release cycle |
| No fix upstream, reachable | Disable the feature, filter at the edge, or replace the library |
| Not reachable | VEX statement tied to the version; re-evaluate on upgrade |

## Pitfalls

- **Missing NVD data is not low risk.** Since April 2026 NIST enriches only priority CVEs and marks others "Not Scheduled", so score and affected-version data may be absent. Use OSV, GitHub advisories and vendor feeds.
- **CVSS base scores assume a worst case** and ignore exposure. Sorting by them alone puts an unreachable parser bug over an exploited login bypass.
- **Distribution backports look unpatched.** Debian and Red Hat fix the flaw without changing the upstream version; scanners without distro advisory data report it anyway.
- **`npm audit fix --force`** installs breaking majors, sometimes downgrades. Prefer an `overrides` entry for a transitive package, with a comment and removal date.
- **Vendored and statically linked copies** escape manifest scanners entirely; scan built artefacts too.
- **Reachability tools miss** reflection, dynamic imports and deserialisation gadget chains. For those classes, treat presence as reachable.

## Verify

- Rescan the deployed image digest, not the branch, and confirm the finding is gone.
- Sample five "not affected" decisions each quarter and reproduce the reasoning.
- Track median age of open known-exploited findings, not total count.

## References

- [CISA Known Exploited Vulnerabilities catalog](https://www.cisa.gov/known-exploited-vulnerabilities-catalog)
- [CISA BOD 26-04](https://www.cisa.gov/news-events/directives/bod-26-04-prioritizing-security-updates-based-risk)
- [NIST: NVD operations update, April 2026](https://www.nist.gov/news-events/news/2026/04/nist-updates-nvd-operations-address-record-cve-growth)
- [Go vulnerability management](https://go.dev/doc/security/vuln/)
