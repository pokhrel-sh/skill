---
name: publish-dual-esm-cjs-packages
description: Decide between ESM-only and dual ESM/CommonJS npm packages and write an exports map whose code and types resolve for every consumer. Use for ERR_REQUIRE_ESM, ERR_REQUIRE_ASYNC_MODULE, ERR_PACKAGE_PATH_NOT_EXPORTED, "Masquerading as CJS", default imports arriving as an object, or singletons that exist twice. Not for registry authentication or release automation.
license: MIT
metadata:
  subcategory: javascript
  technologies: nodejs, typescript, npm
  stage: release
  level: senior
  environment: any
  tools: publint, attw, npm
  outputs: exports map, build configuration, package compatibility check in CI
  related: publish-packages-to-npm-and-pypi, structure-javascript-monorepos, enable-typescript-strict-mode-incrementally
  version: '1.0'
  provenance: original
---

# Publish dual ESM and CommonJS packages

End state: `import` and `require` both work on every Node version you support, TypeScript sees the types that match the file it loads, and CI proves it on the packed tarball.

## Decisions

Node can `require()` synchronous ES modules without a flag from 20.19 and 22.12, and the feature is marked stable from 25.4. That changes the default answer:

| Consumers | Ship |
|---|---|
| Node 22.12 or later, or bundlers | **ESM only.** `require('pkg')` works |
| Older Node, or Jest and other tools with their own CommonJS loader | Dual |
| Stateful package (registry, context, `instanceof` checks) | One format, or dual with a shared CommonJS core |
| Uses top-level await | ESM only, and `require` throws `ERR_REQUIRE_ASYNC_MODULE` |

Going ESM-only is a semver-major change even where `require` works, because the returned value changes shape.

## Workflow

1. **Check what `require` of your ESM returns.** It is a namespace object. A module with `export default fn` gives `{ default: fn }`, so `require('pkg')()` breaks. To hand CommonJS callers the function itself, add a string-named export:

   ```js
   export default function create() {}
   export { create as 'module.exports' };
   ```

   Named exports then vanish for `require` callers unless you attach them to the function.
2. **If you need both, emit both, with separate declaration files.** One `.d.ts` cannot describe two module formats.

   ```json
   {
     "type": "module",
     "exports": {
       ".": {
         "import": { "types": "./dist/index.d.ts", "default": "./dist/index.js" },
         "require": { "types": "./dist/index.d.cts", "default": "./dist/index.cjs" }
       },
       "./package.json": "./package.json"
     },
     "files": ["dist"]
   }
   ```

3. **Mind the order.** Conditions match top to bottom and the first hit wins. `types` comes first inside each branch, and `default` last.
4. **List every subpath people use.** Adding `exports` to an existing package closes all deep imports at once. Search GitHub for `your-pkg/lib/` before releasing, and ship the change as a major version.
5. **Compile declarations with `module: "nodenext"`** so that a missing `.js` extension in a relative import fails in your build rather than in your users'.
6. **Lint the tarball, not the source tree.**

   ```bash
   npx publint --strict
   npx @arethetypeswrong/cli --pack .
   ```

   For an ESM-only package add `--profile esm-only`. Otherwise attw reports "CJS resolves to ESM", which describes your intent.

## Pitfalls

- **Dual package hazard.** An application that imports you and a dependency that requires you load two copies. `instanceof` fails, registries split and React contexts do not match, with no error. Keep state in one CommonJS file that a thin ESM wrapper re-exports.
- **A `.js` file in `dist/cjs` under `"type": "module"`** is parsed as ESM. Use the `.cjs` extension, or put a `package.json` containing `{"type":"commonjs"}` in that directory.
- **`"module"` and `"main"` at the top level** are ignored by Node as soon as `exports` exists. TypeScript 7 also removed the old `node10` resolution that relied on `main`, so do not maintain `typesVersions` workarounds for new majors.
- **Bundling dependencies into the CommonJS build** hides that one of them is ESM-only. Mark them external, then test on the oldest supported Node.
- **`import x from './data.json'`** needs `with { type: 'json' }` in Node ESM, although bundlers accept it without.

## Verify

- In an empty directory, `npm install ./pkg-1.0.0.tgz`, then run one `.mjs` and one `.cjs` consumer on the lowest and highest supported Node versions.
- Type-check a consumer with `moduleResolution: nodenext` from both a `.mts` and a `.cts` file.
- For dual builds, load both formats in one process and assert that exported classes are identical, or document that they are not.

## References

- [Node.js packages: conditional exports](https://nodejs.org/api/packages.html#conditional-exports)
- [Loading ES modules using require()](https://nodejs.org/api/modules.html#loading-ecmascript-modules-using-require)
- [Are the types wrong: problem index](https://github.com/arethetypeswrong/arethetypeswrong.github.io/tree/main/docs/problems)
- [publint rules](https://publint.dev/rules)
