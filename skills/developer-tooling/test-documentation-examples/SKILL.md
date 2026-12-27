---
name: test-documentation-examples
description: Execute the code samples in READMEs, guides and docstrings so they fail CI when the API changes. Use when users report that the quickstart does not work, when snippets use removed parameters, when a Go Example compiles but never runs, when cargo nextest skips doctests, or when setting up doctest, rustdoc or Markdown snippet tests.
license: MIT
metadata:
  subcategory: docs
  technologies: python, rust, go, typescript, markdown
  stage: test
  level: mid
  environment: ci
  tools: pytest, cargo, go test
  outputs: snippet test suite, quickstart smoke test, exemption list
  related: generate-api-reference-docs, build-documentation-site, write-effective-readme, use-snapshot-tests-judiciously, fix-flaky-tests
  version: '1.0'
  provenance: original
---

# Test documentation examples

End state: each published snippet is either executed, compiled, or listed as deliberately untested with a reason, and the quickstart runs against the package users really install.

## Decisions

| Snippet | Check |
|---|---|
| Docstring example of a pure function | Native doctest, output compared |
| Guide with steps that build on each other | One script per page, run in order in one process or shell |
| Sample over 20 lines | Keep it as a real source file with its own test, and include a marked region in the page |
| Needs a paid API or cloud account | Compile or type-check, plus a scheduled run with credentials |
| Fragment meant to be incomplete | Tag as untested; count the tags |

Including from tested files is the most robust, because the snippet cannot differ from what ran. Extraction from Markdown is easier to retrofit.

## Workflow

1. **Inventory the fences** by language, and decide a row for each. Fail CI on a fence with no language tag, otherwise untested code hides there.
2. **Wire up the native runner.**

   ```bash
   pytest --doctest-modules src/ --doctest-glob='*.md' README.md docs/
   cargo test --doc
   go test ./... -run '^Example'
   ```

3. **Test the README of a Rust crate** by attaching it to a hidden item: `#[cfg(doctest)] #[doc = include_str!("../README.md")] struct ReadmeDoctests;`.
4. **Keep setup visible to the runner and hidden from readers.** Rustdoc hides lines starting with `# `. In Python put fixtures in `conftest.py` through `doctest_namespace`. If the setup is something the reader needs, show it.
5. **Run the quickstart twice**: on pull requests against the working tree, and nightly in a clean container against the *published* package. Only the second catches a missing file or an unreleased feature that was already documented.

## Pitfalls

- **A Go example without an `// Output:` comment is compiled but never executed.** Its panics go unnoticed. Use `// Unordered output:` for map iteration.
- **`cargo nextest` does not run doctests**, so switching runners silently drops them. Keep a separate `cargo test --doc` step. Doctests also run only for library targets, not binaries.
- **Edition 2024 merges doctests into one binary.** Examples that depend on crate-level attributes or on their own source location need the `standalone_crate` tag.
- **`ignore` in Rust means not even compiled.** Prefer `no_run` for network code and `compile_fail` for deliberate errors.
- **Python doctest compares text.** Addresses, float digits and set order make it flaky. Turn on `ELLIPSIS` and `NORMALIZE_WHITESPACE`, or show an expression that evaluates to `True`.
- **Prompts in shell snippets** (`$ npm install`) break both extraction and copy-paste. Put commands and output in separate blocks.
- **Unpinned installs in examples** test today's dependency releases. That is right for the nightly job, and a source of unrelated failures on pull requests.

## Verify

- Rename a public parameter without touching the docs. CI must fail and name the file and line of the snippet.
- Count executed examples and print the number. A sudden drop to zero is the common failure, caused by a changed glob.
- Compare that count with the number of fences, and review the exemption list each quarter.
- Follow the quickstart by copy and paste from the *rendered* page. Smart quotes, non-breaking spaces and wrapped lines appear only there.

## References

- [Python doctest](https://docs.python.org/3/library/doctest.html)
- [pytest doctest integration](https://docs.pytest.org/en/stable/how-to/doctest.html)
- [rustdoc documentation tests](https://doc.rust-lang.org/rustdoc/write-documentation/documentation-tests.html)
- [Go testing: examples](https://pkg.go.dev/testing#hdr-Examples)
