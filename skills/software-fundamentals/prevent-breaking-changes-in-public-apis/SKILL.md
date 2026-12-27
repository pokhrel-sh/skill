---
name: prevent-breaking-changes-in-public-apis
description: Detect source, binary, wire and behavioural breaks before release with automated API diffs against the last published version, and run deprecations that users can follow. Use when a patch release broke consumers, deciding whether a change needs a major version, or adding compatibility gates to a library, OpenAPI or protobuf contract. Not for initial interface design; see design-stable-library-apis.
license: MIT
metadata:
  subcategory: dependencies
  technologies: typescript, rust, go, java, python, openapi, protobuf
  stage: release
  level: senior
  environment: ci
  tools: api-extractor, cargo-semver-checks, gorelease, japicmp, griffe, oasdiff, buf
  outputs: compatibility gate in CI, version decision, deprecation plan
  related: design-stable-library-apis, version-http-apis, evolve-protobuf-schemas-safely, publish-packages-to-npm-and-pypi, write-consumer-driven-contract-tests
  version: '1.0'
  provenance: original
---

# Prevent breaking changes in public APIs

End state: CI compares each change with the last *published* version, an intended break is approved explicitly, and users had a working alternative before removal.

## Workflow

1. **Name the contracts that you have.** A package commonly has more than one: compiled signatures, binary linkage, CLI flags and output, configuration files, serialised data, HTTP or protobuf, minimum runtime version.
2. **Add the diff tool for each**:

   ```bash
   npx api-extractor run                       # TypeScript; fails in CI if the committed report changed
   npx @arethetypeswrong/cli --pack .          # exports and types resolve in ESM and CJS
   cargo semver-checks                         # Rust; baseline is the version on crates.io
   go run golang.org/x/exp/cmd/gorelease@latest -base=v1.4.0
   griffe check mypackage --against v1.4.0     # Python
   oasdiff breaking --fail-on ERR base.yaml head.yaml
   buf breaking --against '.git#branch=main'
   ```

   For Java use the japicmp or Revapi plugin; for .NET set `EnablePackageValidation` with a baseline version.
3. **Compare with the last release, not with main.** Several harmless-looking merges can add up, and an unreleased API can change freely.
4. **Test real consumers.** Build two or three downstream projects against the candidate. Tools cannot see behaviour.
5. **When a break is wanted, look for the additive form**: new function beside the old, new optional field, default that maintains old behaviour.
6. **Deprecate with a replacement that is already released**, a compiler-visible marker, one runtime warning per process, and a removal version. Then measure remaining use if you can.
7. **If a bad release escapes**, publish a fixed version at once, then discourage the bad one: `npm deprecate`, a PyPI yank, `cargo yank`, a Go `retract` directive. npm restricts unpublishing after 72 hours, and removal breaks those who pinned it.

## Breaks that people do not expect

| Change | Why it breaks |
|---|---|
| Adding a value to a returned enum or union | Exhaustive switches fail to compile or throw |
| Making a parameter type narrower, or a return type wider | Callers no longer type-check |
| Changing `void` to a return value in Java | Source is fine, already compiled callers get `NoSuchMethodError` |
| Adding a method to an interface that users implement | Implementers fail to compile (Go, TypeScript, Java without `default`) |
| Raising the minimum Node, Python or compiler version | Installs fail; policies differ, so state yours |
| Tightening validation, or a lower default time-out | Compiles, then rejects requests that used to work |
| Adding an `exports` map to `package.json` | Every deep import stops resolving |
| New required field in a request | Old clients receive 400 |
| Changing a constant in Java or C# | The old value stays inlined in compiled callers |

## Decisions

- Fixing a bug that users rely on: if telemetry or an issue search shows reliance, treat it as breaking and gate it by an option.
- Version is `0.y.z`: caret ranges treat `0.y` as the major, so break only when raising `y`.
- Security fix requires a break: release it in a minor with loud notes and a temporary opt-out, and provide backports.

## Pitfalls

- **Types and code version separately.** A `.d.ts` edit alone can break builds in a patch.
- **Approving the report by reflex.** If regenerating the baseline is a habit, the gate is gone; require an API owner's review on that file.
- **Deprecation notices only in the changelog** are read after the break.
- **Internal names re-exported by accident** count as public once someone imports them.

## Verify

- On a branch, remove a public method, add an enum value and rename an optional parameter. The gate should flag each, or you should write down the blind spot.
- Install the packed artefact in an empty project using the oldest supported runtime.
- Code compiled against the previous release runs with the new binary without recompiling, for JVM, .NET and C++.

## References

- [Cargo: SemVer compatibility rules](https://doc.rust-lang.org/cargo/reference/semver.html)
- [.NET library change rules](https://learn.microsoft.com/en-us/dotnet/core/compatibility/library-change-rules)
- [oasdiff breaking changes](https://github.com/oasdiff/oasdiff/blob/main/docs/BREAKING-CHANGES.md)
- [Buf breaking change detection](https://buf.build/docs/breaking/)
