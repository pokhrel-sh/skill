---
name: build-code-generators
description: Build a generator that turns a schema, IDL or annotations into source code with deterministic output, a check mode and safe extension points. Use when replacing hand-copied boilerplate, when regenerated files produce noisy diffs, when builds rerun because timestamps change, or when people edit generated files. Not for rewriting existing source; see write-codemods-with-ast-tools.
license: MIT
metadata:
  subcategory: codegen
  technologies: any
  stage: implement
  level: senior
  environment: any
  tools: formatter, version control
  outputs: generator with write and check modes, golden tests, generated-file conventions
  related: write-codemods-with-ast-tools, generate-api-clients-from-openapi, design-external-domain-specific-languages, use-snapshot-tests-judiciously, build-project-scaffolding-tools
  version: '1.0'
  provenance: original
---

# Build code generators

End state: the same input and generator version always give the same bytes, stale output is detected automatically, and nobody needs to edit a generated file.

## Decisions

- **Is generation justified?** Prefer a runtime library, generics or a macro if the variation is data. Generate when output must be statically typed from an external schema, cross languages, or avoid reflection cost.
- **Commit the output or build it?** Commit when consumers lack the generator (libraries, Go modules) or when reviewers need to see the effect of a schema change. Build it when output is large or every consumer already runs the build tool. Committed output needs the drift gate below.
- **Templates or a syntax-tree printer?** Templates suit output that is mostly fixed text. Once a template contains nested conditionals for commas, imports or indentation, switch to building nodes or to small emit functions.

## Workflow

1. **Parse into your own intermediate model**, validate it there, and report errors with file, line and column of the *input*. A template must never look at raw schema nodes.
2. **Resolve names in one pass**: casing, reserved words, collisions after casing (`user_id` and `userId`), and names that start with a digit. Fail on a collision; a silent suffix changes when an unrelated field is added.
3. **Emit in a defined order.** Use declaration order from the input, or sort. Never iterate an unordered map or a directory listing directly.
4. **Mark the files** so tools recognise them. Go tooling matches a whole line against `^// Code generated .* DO NOT EDIT\.$`; other wording is ignored. Add this for GitHub, which then collapses the diffs:

   ```text
   # .gitattributes
   src/generated/** linguist-generated=true
   ```

5. **Format with the project's pinned formatter** inside the generator. If developers format afterwards, drift checks fail for whitespace.
6. **Write only when content differs**, through a temporary file and rename. Rewriting identical bytes updates the modification time and makes `make`-style builds recompile everything downstream.
7. **Record what you wrote** in a manifest and delete files that are no longer produced. Otherwise a removed schema leaves code that still compiles.
8. **Offer `--check`**, which generates in memory, compares and exits non-zero with the command that fixes it.

## Pitfalls

- **Timestamps, absolute paths, usernames or tool build dates in headers** make every run a diff. Record the generator version and an input hash if you need provenance.
- **Regenerating over hand edits.** Give users a supported seam: partial classes, a subclass or wrapper file created once and never rewritten, or hooks in the schema. "Protected regions" inside generated files lose content when a marker is reformatted.
- **Unescaped input.** A quote, `*/` or newline in a schema description breaks the output, and with an untrusted schema it is code injection into the build. Encode through the target language's literal rules.
- **A generator that imports the code it generates** cannot recover from a broken output. Keep it buildable from a clean checkout.
- **Concurrent invocations** from a parallel build interleave writes to a shared index file. Emit that file in one final step.

## Verify

- Golden files cover one minimal input and one that contains every feature plus reserved words, unicode and empty collections. Review their diffs as you would hand-written code.
- Compile and execute the generated output in tests. Golden comparison alone happily approves code that does not build.
- Run it twice: the second run reports zero files written. Run on Linux, macOS and Windows and compare hashes to catch path separators and line endings.
- Shuffle the order of input files and confirm the bytes are unchanged.

## References

- [Go: generated code convention](https://pkg.go.dev/cmd/go#hdr-Generate_Go_files_by_processing_source)
- [GitHub: customizing how changed files appear](https://docs.github.com/en/repositories/working-with-files/managing-files/customizing-how-changed-files-appear-on-github)
- [Protocol Buffers compiler plugins](https://protobuf.dev/reference/other/)
