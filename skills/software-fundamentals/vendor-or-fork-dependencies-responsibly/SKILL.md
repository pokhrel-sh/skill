---
name: vendor-or-fork-dependencies-responsibly
description: Carry a local change to a third-party library with the lightest mechanism that works, keep it rebased and patched for security, and plan its end. Use when an upstream fix is unmerged, a dependency is abandoned, node_modules was edited by hand, builds must work offline, or an old fork has drifted far behind. Not for choosing a library initially; see evaluate-third-party-dependencies.
license: MIT
metadata:
  subcategory: dependencies
  technologies: npm, go, rust, python, git
  stage: maintain
  level: senior
  environment: any
  tools: git, package manager
  outputs: patch or fork with provenance record, sync procedure, exit condition
  related: evaluate-third-party-dependencies, resolve-dependency-version-conflicts, audit-software-license-compliance, triage-dependency-vulnerabilities, sunset-repositories-and-packages
  version: '1.0'
  provenance: original
---

# Vendor or fork dependencies responsibly

End state: the local change is small, recorded with its base version, visible to security scanning, and has an owner and a condition for removal.

## Choose the lightest mechanism

| Need | Use |
|---|---|
| Different behaviour that the library can be configured or wrapped for | No fork. Adapter in your code |
| Few-line fix, upstream alive | Patch file applied at install |
| Fix is in upstream main but unreleased | Pin to that commit |
| Larger change, several consumers, or upstream slow | Fork, published under your own scope |
| Upstream dead, small and stable code | Vendor the source and own it |
| Offline or reproducible builds without changes | Vendor unmodified, or run a registry mirror |

## Workflow

1. **Offer the fix upstream first**, with a test. Even if ignored, the public link documents your patch.
2. **Apply it in the ecosystem's way**:

   ```bash
   pnpm patch left-pad@1.3.0        # edit the printed directory, then: pnpm patch-commit PATH
   npx patch-package left-pad       # npm: after editing node_modules; add "postinstall": "patch-package"
   go mod edit -replace example.com/lib=github.com/OWNER/lib@v1.4.3-fix.1 && go mod tidy
   go mod vendor                    # unmodified copy; go build then uses vendor/ by default
   ```

   ```toml
   # Cargo.toml: replaces the crate throughout the graph
   [patch.crates-io]
   somecrate = { git = "https://github.com/OWNER/somecrate", rev = "0123abc" }
   ```

   Pin by commit hash, never by branch name: a branch moves, and may be deleted.
3. **Write the record** beside the code: upstream URL, base version and commit, licence, each local change with its reason, owner, exit condition.
4. **For a fork, keep `main` as a mirror of upstream** and put your changes in a short patch series on top. Rebase it on each upstream release; never merge back and forth, or the changes become impossible to list.
5. **Rename a published fork** under your scope and set a version that cannot be confused with upstream's.
6. **Subscribe to upstream advisories** and check monthly whether the exit condition is met.

## Pitfalls

- **Scanners go blind.** They match package name and version. A renamed fork or copied folder will never raise the upstream CVE. Track the original identifier in the record and in your SBOM.
- **Overrides do not travel.** Go `replace` and Cargo `[patch]` apply only in the root project. If you publish a library that needs the fix, your consumers do not get it. PyPI also rejects uploads whose dependencies are direct URLs.
- **`patch-package` skipped.** With `--ignore-scripts`, common in hardened CI, the patch is not applied and the bug ships. Assert the patched behaviour in a test.
- **Hand edits in Go's `vendor/`** build without complaint, because `go mod verify` checks only the module cache, and the next `go mod vendor` erases them. Use `replace` for changes.
- **Git dependencies in npm** are built from source on install, which needs git access and the package's development tools on every machine.
- **Licence duties remain**: keep notices, mark modified files where the licence says so, and do not reuse the project's trademark as your fork's name.
- **Formatting the vendored code** makes every later upstream diff unreadable. Exclude it from linters and formatters.

## Verify

- From a clean clone with an empty package cache, a test that fails on the unpatched version passes.
- `git log --oneline upstream/v1.4.2..fork` lists only recorded changes.
- Trial-rebase onto the newest upstream tag; if it takes over a day, plan the exit now.
- Feed a known old advisory for the package to your process, and see that somebody would be notified.

## References

- [Go modules: replace directive and vendoring](https://go.dev/ref/mod#go-mod-file-replace)
- [pnpm patch](https://pnpm.io/cli/patch)
- [Cargo: overriding dependencies](https://doc.rust-lang.org/cargo/reference/overriding-dependencies.html)
