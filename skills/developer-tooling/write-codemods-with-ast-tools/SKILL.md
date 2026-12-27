---
name: write-codemods-with-ast-tools
description: Write syntax-aware codemods with ast-grep, jscodeshift, LibCST or OpenRewrite that keep formatting, skip lookalikes and can be re-run safely. Use when find-and-replace is too blunt, when a transform reports "0 ok" on TypeScript files, drops comments, or reformats whole files. Not for scheduling a rollout over many teams; see run-automated-code-migrations.
license: MIT
metadata:
  subcategory: codegen
  technologies: javascript, typescript, python, java, ast-grep, jscodeshift, libcst, openrewrite
  stage: implement
  level: mid
  environment: any
  tools: ast-grep, jscodeshift, libcst
  outputs: tested transform, fixture suite, list of skipped sites
  related: run-automated-code-migrations, write-custom-eslint-rules, design-ast-and-visitors, characterize-legacy-code-before-change
  version: '1.0'
  provenance: original
---

# Write codemods with AST tools

End state: a transform that changes exactly the intended sites, leaves every other byte alone, reports what it declined to touch, and does nothing on a second run.

## Decisions

| Situation | Tool |
|---|---|
| Local shape change, any language, no scope analysis | `ast-grep` pattern or YAML rule |
| JavaScript or TypeScript needing scopes or import edits | `jscodeshift` |
| TypeScript needing resolved types | `ts-morph`, which bundles its own TypeScript 6 compiler, so newer syntax may not parse. The programmatic API was absent from `typescript` 7.0 and returned in 7.1 in a different shape, so scripts written against `ts.createProgram` need TypeScript 6 |
| Python | LibCST, not `ast`, which discards comments and whitespace |
| Java or Kotlin needing type attribution | OpenRewrite. The core is Apache licensed; some recipe modules use a source-available licence, so check before redistributing |

## Workflow

1. **Collect real call sites first.** Search broadly and group them by shape: direct call, aliased import, re-export, spread arguments, passed as a value, inside a string or template. Each group becomes a fixture, including the ones you will refuse to convert.
2. **Anchor on the import, not the name.** Resolve the local binding from the import declaration, then rewrite references to it. A method called `format` on another object must not match.
3. **Make unhandled shapes loud.** Emit `path:line reason` and leave the code unchanged. Guessing on `fn(...args)` creates the bug that review will miss.
4. **Run on ten files and read the diff**, then on everything:

   ```bash
   npx jscodeshift -t swap-args.ts --parser=tsx --extensions=ts,tsx --dry --print src/one.ts
   ast-grep run -p 'oldFn($A, $B)' -r 'newFn($B, $A)' -l ts src/
   ```

5. **Run the formatter on changed files only**, in a separate commit.
6. **Run the transform again.** An argument swap is not naturally idempotent: rename the function in the same step, or look for a marker, so a rerun cannot swap back.

## Pitfalls

- **jscodeshift reads only `.js` by default and parses with Babel.** On a TypeScript tree it finds nothing, or fails on syntax, until `--extensions` and `--parser` are set. Use `ts` for files with angle-bracket casts (`<Foo>x`), which are invalid under `tsx`.
- **A file's header comment disappears** when you replace or remove its first statement, because the comment is attached to that node. Copy `comments` to the new first node.
- **Recast keeps formatting only for nodes you did not rebuild.** Mutate the smallest child instead of constructing a new parent.
- **LibCST `leave_*` must start from `updated_node`.** Returning a change based on `original_node` discards edits made in children, visible only in nested calls.
- **An ast-grep pattern must parse on its own.** A bare object property or class method does not; supply `context` and `selector`. `$A` matches exactly one node, `$$$A` any number, and reusing a name demands equal text.
- **Removing an argument leaves a stray comma** in ast-grep unless the fix uses `expandEnd` to include it.
- **Evaluation order.** Swapping `f(next(), next())` changes behaviour. Flag arguments with calls or assignments for manual review.

## Verify

- Fixtures pass for converted, untouched and refused shapes; `ast-grep test` or `defineTest` from `jscodeshift/dist/testUtils` runs them.
- The second full run changes zero files.
- `git diff --stat` file count equals the number of files found by an independent text search, minus the refusal list. Explain any difference.
- The type checker and tests pass, and a search for the old name returns only the refusals.

## References

- [ast-grep: rewrite code](https://ast-grep.github.io/guide/rewrite-code.html)
- [jscodeshift README](https://github.com/facebook/jscodeshift)
- [LibCST codemods tutorial](https://libcst.readthedocs.io/en/latest/codemods_tutorial.html)
- [OpenRewrite licensing](https://docs.openrewrite.org/licensing/openrewrite-licensing)
