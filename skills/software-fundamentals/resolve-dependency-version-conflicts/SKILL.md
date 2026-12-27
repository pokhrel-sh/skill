---
name: resolve-dependency-version-conflicts
description: Diagnose incompatible or duplicate transitive versions, understand how the ecosystem picks one, and fix the graph with the narrowest constraint. Use for npm ERESOLVE, pip "conflicting dependencies", NoSuchMethodError or ClassNotFoundException after an update, "Invalid hook call", instanceof failing across packages, or two copies of one library. Not for Maven enforcement setup; see manage-maven-dependency-convergence.
license: MIT
metadata:
  subcategory: dependencies
  technologies: npm, python, go, rust, java
  stage: debug
  level: mid
  environment: any
  tools: package manager
  outputs: explanation of the conflict path, minimal constraint, expiry note
  related: manage-maven-dependency-convergence, upgrade-major-dependency-versions, vendor-or-fork-dependencies-responsibly, automate-dependency-updates
  version: '1.0'
  provenance: original
---

# Resolve dependency version conflicts

End state: you can name the two packages that disagree and why, one narrow constraint settles it, and the constraint has an expiry condition.

## Know how your tool chooses

| Tool | Rule | Consequence |
|---|---|---|
| npm, pnpm, Yarn | Several versions may coexist | Duplicates break singletons, not installs |
| pip, uv | One version per environment | Unsatisfiable ranges fail, after possibly long backtracking |
| Go modules | Highest of the minimum versions required | You never receive something newer than somebody asked for |
| Cargo | One per semver-compatible range | `0.4` and `0.5` are both linked, and their types differ |
| Maven | Nearest to the root wins, **even if older** | `NoSuchMethodError` at runtime |
| Gradle | Highest wins | Surprise upgrades of transitive packages |

## Workflow

1. **Print who wants what**:

   ```bash
   npm explain react
   uv tree --invert --package urllib3          # or: pipdeptree -r -p urllib3
   go mod graph | grep 'example.com/lib@' ; go mod why -m example.com/lib
   cargo tree --duplicates ; cargo tree -i syn@1
   mvn dependency:tree -Dverbose -Dincludes=com.google.guava
   ./gradlew dependencyInsight --dependency guava --configuration runtimeClasspath
   ```

2. **Try the honest fix first**: update the direct dependency whose range is outdated. Most conflicts are one stale parent.
3. **Otherwise constrain at the root, for one path only**:

   ```json
   { "overrides": { "old-plugin": { "semver": "^7.5.2" } } }
   ```

   The equivalents are `resolutions` in Yarn, `[tool.uv] override-dependencies`, `replace` in Go, `[patch]` in Cargo, `dependencyManagement` in Maven, `constraints` in Gradle.
4. **Test the combination that upstream never tested**, on the code path of the package you forced.
5. **Write down why and until when**, beside the override, with a link to the upstream issue.

## Decisions

- Runtime duplicate of something with identity or global state (React, GraphQL, a tracing API, a validator whose classes you compare): there must be one copy. Make libraries declare it as a peer dependency.
- Duplicate of a stateless helper: ignore it unless size matters.
- Python application with two irreconcilable tools: separate environments (`uvx`, `pipx`, or another service). Do not force a pin.
- Two Java libraries need incompatible majors: shade one of them.
- You publish a library: keep ranges wide and test the lowest too, with `uv --resolution lowest-direct` or `cargo +nightly -Z minimal-versions`.

## Pitfalls

- **`--legacy-peer-deps` hides the conflict** and spreads: everyone who installs needs it, and CI differs from laptops. Treat it as diagnosis only.
- **Overrides count only in the root project.** npm `overrides` and Go `replace` inside a published package have no effect on its consumers.
- **Deleting the lockfile** changes hundreds of versions to fix one. Update a single package by name.
- **`instanceof` is false for a correct object** when two copies are loaded, and symlinked local packages (`npm link`) cause this as well.
- **"Works in the IDE"** while the server fails: the container supplies its own older jar. Print `Foo.class.getProtectionDomain().getCodeSource()`.
- **`pip install` run twice** does not consider earlier installs as one problem. Resolve everything in one command, then run `pip check`.

## Verify

- A clean install from the lockfile passes without extra flags.
- The tree command shows the expected number of copies.
- The failing call site has a test that runs with real versions.
- Quarterly, remove each override and see whether the resolver still complains; delete those that are no longer needed.

## References

- [npm package.json: overrides](https://docs.npmjs.com/cli/v11/configuring-npm/package-json#overrides)
- [Go modules: minimal version selection](https://go.dev/ref/mod#minimal-version-selection)
- [Maven: dependency mediation](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Cargo: dependency resolution](https://doc.rust-lang.org/cargo/reference/resolver.html)
