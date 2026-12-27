---
name: enable-typescript-strict-mode-incrementally
description: Turn on TypeScript strict flags in an existing codebase one flag and one folder at a time, keeping CI green. Use when enabling strict yields thousands of errors, upgrading to TypeScript 6 or 7 suddenly breaks the build because strict is now the default, or strictNullChecks and noImplicitAny were postponed for years. Not for slow type checking.
license: MIT
metadata:
  subcategory: javascript
  technologies: typescript
  stage: migrate
  level: mid
  environment: any
  tools: tsc, type-coverage
  outputs: flag rollout plan, strict tsconfig, error ratchet
  related: speed-up-typescript-type-checking, design-typescript-discriminated-unions, run-automated-code-migrations, plan-large-scale-migrations
  version: '1.0'
  provenance: original
---

# Enable TypeScript strict mode incrementally

End state: `strict` is on for the entire repository with no per-folder exceptions, reached through reviewable pull requests that never blocked feature work.

## Discover

- `npx tsc -v`. From TypeScript 6.0 `strict` defaults to `true`. If your `tsconfig.json` never mentioned it, the upgrade switches it on. Write `"strict": false` explicitly, upgrade, and only then start this migration.
- Expect other upgrade noise that looks like strictness. In 6.0 and later `types` defaults to `[]`, so `describe`, `process` and `Buffer` become "cannot find name". List the packages: `"types": ["node", "jest"]`.
- Count errors per flag, one at a time:

  ```bash
  for f in noImplicitAny strictNullChecks strictFunctionTypes strictBindCallApply noImplicitThis useUnknownInCatchVariables; do
    printf '%s ' "$f"; npx tsc --noEmit -p . --strict false --"$f" | grep -c 'error TS'
  done
  ```

## Workflow

1. **Switch on every flag that already reports zero**, plus those with a handful of errors. Usually that is `strictBindCallApply`, `noImplicitThis` and `strictFunctionTypes`.
2. **`noImplicitAny` next.** Its errors are local and a codemod can annotate many of them. Do it before null checks, because an implicit `any` hides null errors that would otherwise surface twice.
3. **`strictNullChecks` is most of the work.** Convert in dependency order, leaves first. Under project references, a strict package reads declarations from which a loose package has already dropped `undefined`, so its real errors appear only after the leaf is converted.
4. **`strictPropertyInitialization` last.** It requires `strictNullChecks`, and mostly concerns classes filled in by an ORM or a dependency injection framework.
5. **Choose how to hold the line:**

   | Repository | Mechanism |
   |---|---|
   | Already uses project references | `strict` per package, leaf packages first |
   | One large `tsconfig.json` | a second config with `strict: true` and a growing `files` list, both run in CI |
   | Few errors, many files | `// @ts-expect-error` on each, with a count that may only fall |

   With a second config, imported files are checked under it too, even when they are not listed. That is why leaves go first.
6. **Collapse the scaffolding** when the list covers everything: set `strict: true` and delete the second config and the individual flags.

## Pitfalls

- **Fixing errors with `!` and `as`.** They compile to nothing and make the null bug permanent. For a mechanical first pass prefer `@ts-expect-error`: it can be found by search, and it fails once it is no longer needed.
- **`@ts-ignore`** never reports that it has become redundant. Ban it with a lint rule at the start.
- **Libraries compiled without `strictNullChecks` publish wrong types.** Their `.d.ts` files drop `| undefined`, so strict consumers trust values that may be missing. Convert shared packages before applications.
- **Defaulting to silence an error.** Replacing `user.name` with `user.name ?? ''` changes behaviour, often by storing an empty string. Decide whether absence is legal at that point.
- **Editor plugins for per-file strictness** hook into the compiler API that TypeScript 7.0 dropped and 7.1 replaced. Check that yours supports your version before building the plan on it.
- **Stopping at `strict`.** It does not include `noUncheckedIndexedAccess` or `exactOptionalPropertyTypes`, so `items[0].id` still compiles on an empty array. Schedule them as separate steps.

## Verify

- `npx tsc --showConfig -p tsconfig.json` prints the effective options, including those inherited through `extends`. Read that rather than the file.
- A file with `const s: string = null;` fails in every package.
- `npx type-coverage --strict --at-least N` prevents `any` from replacing the errors you removed.
- The `@ts-expect-error` count is recorded in CI and is lower than last month.

## References

- [tsconfig reference: strict](https://www.typescriptlang.org/tsconfig/#strict)
- [Announcing TypeScript 6.0: new defaults](https://devblogs.microsoft.com/typescript/announcing-typescript-6-0/)
- [Announcing TypeScript 7.0](https://devblogs.microsoft.com/typescript/announcing-typescript-7-0/)
