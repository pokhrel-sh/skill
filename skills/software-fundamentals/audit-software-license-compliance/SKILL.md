---
name: audit-software-license-compliance
description: Inventory third-party licences in what you actually ship, classify obligations by how you distribute, fix gaps and enforce a policy in CI. Use before a release, acquisition, or open-sourcing a repository, when a scanner reports GPL, AGPL, SSPL, BUSL or UNKNOWN, or when legal asks for a notices file. Not for producing the component inventory format; see generate-and-consume-sboms.
license: MIT
metadata:
  subcategory: dependencies
  technologies: any
  stage: release
  level: mid
  environment: any
  tools: licence scanner, ci system
  outputs: licence inventory, exceptions register, notices file, CI policy
  related: generate-and-consume-sboms, evaluate-third-party-dependencies, vendor-or-fork-dependencies-responsibly, manage-open-source-project-governance
  version: '1.0'
  provenance: original
---

# Audit software license compliance

End state: every shipped component has a known licence and a met obligation, exceptions carry a legal decision, and CI rejects new unknowns. This procedure collects facts; counsel decides on interpretation.

## Workflow

1. **Describe distribution first**, since it triggers the obligations: hosted service, downloadable binary, mobile app, container image, firmware, JavaScript sent to browsers. One product usually has several, and front-end bundles *are* distribution.
2. **Inventory the artefact, not only the manifest**:

   ```bash
   pip-licenses --from=mixed --format=csv
   go-licenses report ./... > licenses.csv
   cargo deny check licenses
   scancode --license --copyright --json-pp scan.json path/to/unpacked-artifact
   ```

   Add what package managers miss: vendored and copied files, fonts, icons, datasets, model weights, base image packages, statically linked C libraries.
3. **Normalise to SPDX expressions** and read them exactly. `MIT OR Apache-2.0` lets you choose. `MIT AND BSD-3-Clause` binds you to both. `GPL-2.0-only WITH Classpath-exception-2.0` differs greatly from plain GPL.
4. **Resolve unknowns by opening the source** at the shipped version. No licence at all means no permission, not public domain.
5. **Classify by use**, with the table below as a starting point for counsel.
6. **Meet the obligations**: notices file with full texts and copyright lines, NOTICE contents for Apache-2.0, a source offer where needed, changes marked.
7. **Enforce with an allow-list**, plus an exceptions file holding package, version, reason, approver and date.

## Typical starting classification

| Group | Hosted service | Distributed product |
|---|---|---|
| MIT, BSD, ISC, Apache-2.0 | Allow | Allow, with notices |
| MPL-2.0, EPL-2.0 | Allow | Allow; publish changes to covered files |
| LGPL | Allow | Review how it is linked and whether users can replace it |
| GPL | Usually allowed, not conveyed | Review: may cover the combined work |
| AGPL-3.0 | Review: a modified version used over a network must offer its source | Review |
| SSPL, BUSL, Commons Clause, "non-commercial" | Review: use restrictions, not open source | Review |
| None, unknown | Reject | Reject |

## Pitfalls

- **Licences change between versions.** Redis moved from BSD to RSALv2/SSPLv1 at 7.4 and added AGPLv3 as an option at 8. Record name, version and licence together, and compare on each upgrade.
- **Metadata is self-declared.** The registry field may say MIT while a bundled folder is GPL. Scan files for components that you ship.
- **GPL-2.0-only and Apache-2.0** are considered incompatible by the FSF, although each is acceptable alone.
- **Minifiers delete notices.** Make the bundler extract licence comments into a shipped file.
- **Copied snippets.** Stack Overflow content is CC BY-SA, with version depending on date; attribute it or rewrite it.
- **Dev tools are not always exempt.** Generators and runtimes can put their own code in your output.
- **A deny-list** passes every licence nobody thought of. Allow-lists fail safely.

## Verify

- The number of components in the unpacked artefact equals the number of notices entries, with zero unknown.
- Add a test dependency with a forbidden licence on a branch; CI fails and names it.
- The notices file is reachable from the product that users receive, not only from the repository.
- A lawyer or designated reviewer has signed each exception.

## References

- [SPDX licence list](https://spdx.org/licenses/)
- [GNU licences FAQ](https://www.gnu.org/licenses/gpl-faq.html)
- [Apache 2.0 and GPL compatibility](https://www.apache.org/licenses/GPL-compatibility.html)
- [cargo-deny licence checks](https://embarkstudios.github.io/cargo-deny/checks/licenses/index.html)
