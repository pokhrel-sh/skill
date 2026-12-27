---
name: shrink-javascript-bundles
description: Reduce the JavaScript a page downloads and executes by finding what is in it, why it is there, and splitting or replacing it. Use when the initial bundle is hundreds of kilobytes, a small import pulls in a whole library, manualChunks fails after a Vite 8 upgrade, duplicate package versions ship, or code splitting produced request waterfalls.
license: MIT
metadata:
  subcategory: performance
  technologies: vite, rolldown, webpack, nextjs, javascript
  stage: optimize
  level: mid
  environment: browser
  tools: bundle analyzer, chrome devtools coverage, npm
  outputs: bundle report, split points, ci size budget
  related: improve-interaction-to-next-paint, set-performance-budgets, structure-react-server-components, handle-browser-compatibility-and-polyfills, structure-javascript-monorepos
  version: '1.0'
  provenance: original
---

# Shrink JavaScript bundles

End state: each route loads only what its first view needs, the largest modules are there on purpose, and CI fails when the entry grows.

## Discover

- **Next.js 16.1+**: `npx next analyze` for Turbopack; `@next/bundle-analyzer` for webpack. The build no longer prints First Load JS.
- **Vite**: add `rollup-plugin-visualizer`, with `gzipSize` on.
- **Anything with source maps**: `npx source-map-explorer 'dist/assets/*.js'`.

Then open the Coverage tab on the live page. High unused percentages in a chunk show where splitting helps; low ones mean the code is really needed and must be replaced.

Rank by **compressed size for transfer and by uncompressed size for CPU**. Parsing and execution follow the latter.

## Workflow

1. **Explain the top ten modules**: who imports each? `npm ls $PACKAGE` or `npm explain $PACKAGE` finds duplicate versions; fix with an aligned range or an `overrides` entry.
2. **Remove**: locale packs, whole icon sets, polyfills for browsers you do not support, two date libraries, a Markdown parser that could run on the server.
3. **Fix tree shaking**: import from the ES module build, avoid namespace re-exports, and set `"sideEffects": false` (listing CSS files) in your own packages.
4. **Split by route, then by interaction**: editors, charts, maps, PDF and admin tools through `import()`. Start the import on `pointerenter` or focus to hide the delay.
5. **Adjust chunk grouping last.** Vite 8 uses Rolldown: the object form of `manualChunks` is gone and the function form is deprecated.

   ```js
   export default {
     build: {
       rolldownOptions: {
         output: {
           codeSplitting: {
             groups: [{ name: 'react', test: /node_modules[\\/](react|react-dom|scheduler)[\\/]/ }],
           },
         },
       },
     },
   };
   ```

6. **Set a budget** on compressed entry size per route in CI, with the analyzer report as an artifact.

## Pitfalls

- **`build.rollupOptions` is silently ignored in Vite 8 when `rolldownOptions` is present as well.** Move everything to one.
- **One giant `vendor` chunk** changes with every dependency bump and sends admin-only libraries to everybody.
- **Too many chunks** cost requests and compression ratio. Dynamic imports inside dynamic imports become waterfalls; check that `modulepreload` links are emitted.
- **A static import anywhere cancels the dynamic one.** Bundlers warn that the module will not move to another chunk, and the warning is easy to miss.
- **`import * as Icons` with a runtime key** keeps every icon.
- **Type-only imports that are not marked `import type`** may keep a module alive for side effects.
- **An old browser target** adds helpers for syntax all current browsers support. Vite 8 defaults to Baseline widely available.
- **Lazy loading something visible at first paint** just makes it later.

## Verify

- Record compressed totals per route from the Network panel with cache disabled, before and after.
- Click every newly lazy feature on Slow 4G. Each has a pending state, and works after a deployment has replaced the chunks.
- Run the production build locally and use the app: wrong `sideEffects` flags typically show as missing styles, not errors.
- Compare script evaluation time in a trace at 4x throttling. If size fell and time did not, the remaining cost is execution.

## References

- [Vite: migration from v7](https://vite.dev/guide/migration)
- [Rolldown: manual code splitting](https://rolldown.rs/in-depth/manual-code-splitting)
- [Next.js package bundling](https://nextjs.org/docs/app/guides/package-bundling)
- [webpack tree shaking](https://webpack.js.org/guides/tree-shaking/)
