---
name: design-stable-library-apis
description: Shape a library's public surface before the first stable release so it can grow without breaking users, covering visibility, options, errors, async and leaked dependencies. Use when designing an SDK or shared package, preparing a 1.0, or when every small addition needs a major version. Not for detecting breaks in an existing API; see prevent-breaking-changes-in-public-apis.
license: MIT
metadata:
  subcategory: design
  technologies: any
  stage: design
  level: senior
  environment: any
  tools: api reporter, type checker
  outputs: reviewed public surface, extension points, stability policy, sample client code
  related: prevent-breaking-changes-in-public-apis, design-multi-language-sdks, publish-packages-to-npm-and-pypi, manage-cpp-abi-compatibility
  version: '1.0'
  provenance: original
---

# Design stable library APIs

End state: the exported surface is small and deliberate, common future additions are minor releases, and every exported name has a caller who needs it.

## Workflow

1. **Write the calling code first.** Three short programs: the simplest use, the most demanding real use, and error recovery. If the first needs more than a few lines of setup, redesign before implementing.
2. **Export nothing by default.** Put everything in internal scope and promote names that the sample programs use. Enforce it: `exports` in `package.json`, Go `internal/` directories, Java modules, `pub(crate)`, an explicit `__all__`.
3. **Leave room in each signature** using the table below.
4. **Keep dependencies out of the surface.** If you return a third-party type, that package's major version becomes yours. Wrap it, or declare it a peer dependency on purpose.
5. **Specify behaviour that types omit**: thread safety, ordering, ownership and closing, blocking, retries, and which errors callers may match on.
6. **Generate a surface report and commit it**, so that reviewers see each public change as a diff.
7. **Release 0.x to two real consumers.** Watch where they reach into internals; those are missing features, not misuse.

## Room to grow

| Language | Breaks later | Do instead |
|---|---|---|
| TypeScript, JavaScript | Growing positional parameters | One options object after the required argument |
| Python | Renaming or reordering parameters | Keyword-only after `*`; positional-only with `/` for names you may change |
| Go | Adding a method to an exported interface that others implement | Accept small interfaces, return structs; add an unexported method if nobody should implement it |
| Rust | New enum variant or public struct field | `#[non_exhaustive]`, private fields with a builder |
| Java | New abstract interface method | `default` method, or a sealed interface |
| Any | `boolean` parameter that becomes three modes | Enum or string union from the start |

## Decisions

- Convenience helper that users can write in three lines: leave it out. Adding is cheap, removing takes a major version.
- Synchronous or asynchronous: if any plausible implementation needs I/O, expose async now. Converting later changes every caller.
- Extension by subclassing or by callback: choose callbacks. Subclasses depend on which internal methods call each other.
- Unsure about a feature: ship it under an `experimental` import path that is documented as exempt from versioning. A naming suffix alone gets ignored.

## Pitfalls

- **Observable behaviour becomes contract.** Users will parse messages, rely on iteration order and on timing. Randomise or explicitly document what you do not promise.
- **Returning a concrete mutable collection** lets callers modify your state and prevents changing the type.
- **Global state** such as a default client or registry fails when two versions of the package load in one process, which npm does routinely.
- **Logging to stdout or configuring the root logger** in a library alters the host application.
- **Errors as bare strings** force substring matching. Export types or codes on day one.
- **Docs-only privacy.** An underscore or an "internal" comment does not prevent imports; packaging rules do.

## Verify

- Compile the three sample programs in CI against the built artefact, not the source tree.
- Simulate next year's change: add an option, an error kind and an enum value, then rebuild the samples unmodified.
- Someone outside the team completes the basic task from the reference page alone while you watch silently.
- The surface report has no name that is absent from docs and samples.

## References

- [Rust API guidelines: future proofing](https://rust-lang.github.io/api-guidelines/future-proofing.html)
- [Go: keeping your modules compatible](https://go.dev/blog/module-compatibility)
- [Hyrum's law](https://www.hyrumslaw.com/)
- [Node.js package exports](https://nodejs.org/api/packages.html#exports)
