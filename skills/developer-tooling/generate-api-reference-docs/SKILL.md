---
name: generate-api-reference-docs
description: Generate library or HTTP API reference from source and fail CI when public symbols are undocumented or internals leak in. Use when setting up TypeDoc, Sphinx autodoc, rustdoc, Javadoc or an OpenAPI renderer, when autodoc fails with ModuleNotFoundError, when docs.rs misses feature-gated items, or when pkg.go.dev shows no documentation.
license: MIT
metadata:
  subcategory: docs
  technologies: typescript, python, rust, go, java, openapi
  stage: implement
  level: mid
  environment: ci
  tools: typedoc, sphinx, rustdoc, javadoc, redocly
  outputs: reference site build, documentation coverage gate, public surface list
  related: build-documentation-site, test-documentation-examples, design-stable-library-apis, generate-api-clients-from-openapi, prevent-breaking-changes-in-public-apis
  version: '1.0'
  provenance: original
---

# Generate API reference docs

End state: the reference lists exactly the supported public surface, is built from the released code, and a new public symbol without a description fails the pull request.

## Workflow

1. **Define what is public before generating.** Use the package's `exports`, `__all__`, visibility modifiers or a tag. Generated pages turn every listed symbol into a promise in users' eyes.
2. **Turn on the strict mode** for the language, using the table.
3. **Set the bar for a description.** It says what the name and type cannot: units, ranges, defaults, errors raised, thread safety, side effects, and what happens on empty input. "Gets the user" on `getUser` should not pass review.
4. **Link into the guides.** Reference answers "what exactly"; each main type needs one link to a how-to page.
5. **Build from the tag, not from main**, and show the version on each page.
6. **Diff the surface.** Commit a plain list of public symbols, or use the language's API checker, so that reviewers notice additions as well as removals.

| Language | Strict build | Worth knowing |
|---|---|---|
| TypeScript | `typedoc --treatWarningsAsErrors` with `validation.notDocumented` | Reports symbols that are referenced but not exported, which is often a real packaging bug. TypeDoc 0.28 supports TypeScript up to 6.0, so a repository on 7 needs a separate 6.x install |
| Python | `sphinx-build -W --keep-going -n` | `-n` reports unresolved cross-references, which are silent otherwise |
| Rust | `RUSTDOCFLAGS="-D warnings" cargo doc --no-deps --all-features` | Add `#![warn(missing_docs)]` in the crate root |
| Go | A linter with exported-comment rules | Comments start with the symbol's name; no build step exists |
| Java | `javadoc -Xdoclint:all -Werror` | Publish the `-javadoc` JAR, which IDEs show inline |
| HTTP | Lint OpenAPI for missing `description` and `example` | Render with Redoc, Scalar or Swagger UI |

## Pitfalls

- **Sphinx autodoc imports your code.** Missing native dependencies or import-time side effects break the docs build. List heavy modules in `autodoc_mock_imports`, or use a static extractor such as Griffe or `sphinx-autoapi`.
- **Mocked base classes hide inheritance.** A class deriving from a mocked type loses its methods in the output, with no error. Compare member counts after adding a mock.
- **docs.rs builds with default features and no network.** Set `all-features = true` under `[package.metadata.docs.rs]`, and make build scripts skip downloads when `DOCS_RS` is set.
- **pkg.go.dev hides documentation** for modules without a recognised redistributable licence. Fix the `LICENSE` file, not the comments.
- **Coverage percentages reward noise.** People satisfy the gate by restating the name. Gate on "no *new* undocumented public symbols" and leave quality to review.
- **Examples inside comments go stale** without anyone noticing unless they run; see `test-documentation-examples`.

## Verify

- Add an undocumented public function on a branch, then a link to a symbol that does not exist. Both builds must fail.
- Compare the symbols in the output with what a consumer can import from the packed artefact. Neither list may contain extras.
- Search the generated site for internal hostnames, ticket numbers and `@internal` items.
- Open the page of the most used function and check that a signature with generics is readable on a laptop.

## References

- [TypeDoc validation options](https://typedoc.org/documents/Options.Validation.html)
- [Sphinx autodoc](https://www.sphinx-doc.org/en/master/usage/extensions/autodoc.html)
- [docs.rs metadata](https://docs.rs/about/metadata)
- [Go doc comments](https://go.dev/doc/comment)
