---
name: speed-up-typescript-type-checking
description: Measure and cut tsc and editor latency by fixing program size, expensive types and project layout, and by tuning the native TypeScript 7 compiler. Use when tsc takes minutes, the editor lags on completions, tsc runs out of memory in CI, "Type instantiation is excessively deep and possibly infinite" appears, or CI checks got slower after a dependency was added.
license: MIT
metadata:
  subcategory: javascript
  technologies: typescript
  stage: optimize
  level: senior
  environment: any
  tools: tsc, analyze-trace
  outputs: diagnostics baseline, trace analysis, tuned compiler configuration
  related: structure-javascript-monorepos, enable-typescript-strict-mode-incrementally, design-typescript-discriminated-unions, speed-up-ci-pipelines
  version: '1.0'
  provenance: original
---

# Speed up TypeScript type checking

End state: you know which phase dominates, the change that addressed it is measured, and CI alerts when the figures drift.

## Discover

Run `npx tsc -v`, then `npx tsc --noEmit --incremental false --extendedDiagnostics`, and write down Files, Types, Instantiations, Memory and the time per phase.

- **Many files, high parse and bind time**: the program includes things it should not.
- **Check time dominates, Instantiations in the millions**: a few types are expensive.
- **Large "Changes compute" or build-info time**: the incremental or reference set-up costs more than it saves.

## Workflow

1. **Upgrade first if you are on 5.x or 6.x.** TypeScript 7 is a native port; Microsoft reports typical full builds 8 to 12 times faster. Go through 6.0, fix everything it deprecates (`baseUrl`, `moduleResolution: node`, `target: es5`), and then move. 7.0 has no programmatic API and 7.1 introduces a different one, so check typescript-eslint and any Vue, Svelte or Angular checker. If one still needs the old API, alias it:

   ```json
   {
     "devDependencies": {
       "@typescript/native": "npm:typescript@^7.0.2",
       "typescript": "npm:@typescript/typescript6@^6.0.2"
     }
   }
   ```

2. **Shrink the program.** `npx tsc --noEmit --explainFiles > why.txt` gives the reason for each file. Usual finds: `dist` output matched by `include`, test fixtures, every `@types` package, and a barrel that drags in a whole component library. List `types` explicitly and turn on `skipLibCheck`.
3. **Find the expensive types.**

   ```bash
   npx tsc --noEmit --incremental false --generateTrace trace
   npx @typescript/analyze-trace trace
   ```

   Then change the declaration at the hot spot, not the call site:
   - Replace large intersections with `interface A extends B, C`. Interface relations are cached by name; intersections are compared member by member.
   - Annotate the return types of exported functions that return inferred schema, router or query-builder types.
   - Split unions beyond a few hundred members, since comparing two unions is quadratic in the worst case.
4. **Split into project references** when check time stays high after that. Use `composite: true` and `tsc -b`, and draw the boundaries where few files change together.
5. **Tune parallelism for the machine** (7.x). The default is four checker workers. `--checkers 8` helps on a large workstation; on a two-core CI runner `--checkers 1` avoids duplicated work and memory. With `-b`, `--builders` multiplies `--checkers`, so four by four can mean sixteen checkers.
6. **Keep the cache.** Persist `.tsbuildinfo` between CI runs, keyed on the compiler version, `tsconfig.json` and the lockfile.

## Pitfalls

- **Different `--checkers` values can surface order-dependent errors.** Fix the value in the shared config if CI and laptops disagree.
- **`isolatedModules` does not speed up checking.** It constrains your code so that another tool can transpile it. The gain comes from letting esbuild or swc emit while `tsc --noEmit` runs alongside.
- **`assumeChangesOnlyAffectDirectDependencies`** is fast because it skips files that could break. Acceptable in watch mode, wrong as a merge gate.
- **Raising `--max-old-space-size`** affects only the JavaScript compiler (6.x and earlier). The native one runs outside V8.
- **Blaming the compiler for lint time.** Type-aware lint rules build their own program. Time `eslint` separately, with `TIMING=1`.
- **"Excessively deep"** usually has a recursive conditional type without a base case for `any`. Test the type with `any` and with a wide `string` as input.

## Verify

- Record cold and warm times three times each on the CI machine type, not on a laptop.
- Instantiations and Types fell, not just seconds. Those counts are stable between machines, so put a threshold on them in CI.
- Introduce a type error in a leaf package and confirm that the incremental build still reports it in a dependent package.

## References

- [TypeScript wiki: performance](https://github.com/microsoft/TypeScript/wiki/Performance)
- [Announcing TypeScript 7.0: parallelization controls](https://devblogs.microsoft.com/typescript/announcing-typescript-7-0/)
- [Project references](https://www.typescriptlang.org/docs/handbook/project-references.html)
- [Performance tracing](https://github.com/microsoft/TypeScript/wiki/Performance-Tracing)
