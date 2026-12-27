---
name: write-custom-eslint-rules
description: Write, test and ship project-specific ESLint rules for flat config, with safe autofixes and optional type information. Use when a team convention keeps being repeated in review, when a rule crashes on ESLint 10 with "context.getSourceCode is not a function", when a fix corrupts code, or when linting became slow after adding a rule. Not for one-off rewrites; see write-codemods-with-ast-tools.
license: MIT
metadata:
  subcategory: codegen
  technologies: javascript, typescript, eslint, typescript-eslint
  stage: implement
  level: mid
  environment: node.js
  tools: eslint, ruletester, ast explorer
  outputs: rule module, ruletester suite, local plugin wiring
  related: write-codemods-with-ast-tools, run-automated-code-migrations, structure-javascript-monorepos, consolidate-duplicated-functionality
  version: '1.0'
  provenance: original
---

# Write custom ESLint rules

End state: the rule reports only real violations, its fix never changes behaviour, and its message tells the reader what to do instead.

## Discover

- Run `npx eslint --version`. ESLint 10 dropped eslintrc support and the old `context.getX()` methods; use `context.sourceCode`, `context.filename` and `sourceCode.getScope(node)`.
- Check whether configuration already covers it. `no-restricted-imports`, `no-restricted-globals` and `no-restricted-syntax` (an esquery selector plus a message) handle many conventions with no code to maintain. Write a rule when you need a fix, options, scope analysis or types.

## Workflow

1. **Write the invalid and valid cases first**, including aliased imports, shadowed names, optional chaining, and `// comment` inside the reported node.
2. **Find the narrowest selector.** Listening on `CallExpression[callee.name="fetch"]` skips work that a handler on every `CallExpression` would do.
3. **Resolve names through scope.** A local variable called `fetch` is not the global. `sourceCode.isGlobalReference(node)` answers this directly:

   ```js
   export default {
     meta: {
       type: "problem",
       fixable: "code",
       schema: [],
       messages: { useWrapper: "Call httpClient() so retries and auth apply." },
     },
     create(context) {
       return {
         'CallExpression[callee.name="fetch"]'(node) {
           if (!context.sourceCode.isGlobalReference(node.callee)) return;
           context.report({ node: node.callee, messageId: "useWrapper" });
         },
       };
     },
   };
   ```

4. **Choose fix or suggestion.** `fix` runs unattended under `--fix` and on save, so it must preserve behaviour. If the result needs an import, an `await` or a judgement, use `suggest` with `meta.hasSuggestions: true`.
5. **Load it as an inline plugin**: import the module in `eslint.config.js` and set `plugins: { local: { rules: { "use-http-client": rule } } }`. No publishing is needed for one repository.
6. **Introduce it at `error`** with existing hits recorded by `--suppress-rule local/use-http-client`. Warnings are ignored within a week.

## Pitfalls

- **Options are rejected without `meta.schema`.** Declare a schema and set `additionalProperties: false`, or a misspelt option passes unnoticed. Use `meta.defaultOptions` instead of merging by hand.
- **Fixes delete comments.** Before replacing a node, check `sourceCode.getCommentsInside(node)` and skip the fix if any are present.
- **Overlapping fixes are dropped for that pass.** ESLint repeats up to 10 passes, so two rules that undo each other end in an arbitrary state. Touch the smallest range you can.
- **RuleTester applies a single pass**, so `output` may legitimately still contain a violation. Give an array for multiple passes.
- **ESLint 10 is stricter in tests**: `errors` or `output` on a valid case, and `type` in an error object, are now failures. Fixer text must be a string.
- **Type-aware rules cost the whole program's type check.** They need `ESLintUtils.getParserServices(context)` and `projectService`. As of late 2026 typescript-eslint's peer range ends below TypeScript 6.1, so a repository on TypeScript 7 must keep a TypeScript 6 install for linting.

## Verify

- `TIMING=1 npx eslint .` prints the slowest rules; yours should not lead the list.
- Run with `--fix` over the full codebase in a scratch branch, then type-check and test. Read thirty of the changes.
- Run `--fix` again. The working tree must not change.
- Sample ten reports. If more than one is a false positive, narrow the rule before enabling it, because each `eslint-disable` teaches people to ignore it.

## References

- [ESLint custom rules](https://eslint.org/docs/latest/extend/custom-rules)
- [Migrate to ESLint 10](https://eslint.org/docs/latest/use/migrate-to-10.0.0)
- [typescript-eslint custom rules](https://typescript-eslint.io/developers/custom-rules/)
