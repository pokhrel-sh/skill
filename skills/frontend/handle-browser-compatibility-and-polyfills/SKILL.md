---
name: handle-browser-compatibility-and-polyfills
description: Define a supported browser set from real traffic, transpile and polyfill to match, and degrade newer CSS and APIs safely. Use when a page is blank in an older Safari, "is not a function" errors come from one browser, the build ships needless polyfills, a team argues whether a CSS feature is safe, or polyfill.io is still referenced.
license: MIT
metadata:
  subcategory: quality
  technologies: browserslist, core-js, vite, babel
  stage: maintain
  level: mid
  environment: browser
  tools: browserslist, eslint-plugin-compat, playwright, real devices
  outputs: support policy, build targets, feature fallbacks
  related: shrink-javascript-bundles, use-container-queries-for-components, debug-production-javascript-with-source-maps, build-framework-agnostic-web-components
  version: '1.0'
  provenance: original
---

# Handle browser compatibility and polyfills

End state: one versioned policy drives syntax targets, polyfills, CSS prefixes and lint, and anything newer than the policy has a tested fallback.

## Discover

- Export 90 days of browser versions from analytics and weigh by revenue or tasks, not visits. Old iOS deserves special attention, because every browser on an iPhone uses the system WebKit and cannot be updated on its own.
- Compare the error rate per browser in monitoring. A version with many sessions and no conversions may already be broken.
- `npx browserslist` shows what the present configuration resolves to.

## Workflow

1. **Write the policy as a query.** Browserslist understands Baseline:

   ```json
   {
     "browserslist": [
       "baseline widely available with downstream",
       "ios_saf >= 16.4"
     ]
   }
   ```

   "Widely available" means supported by all core browsers for at least 30 months.
2. **Separate three problems.** Syntax (`?.`, class fields) is solved by the compiler. Missing functions (`Array.prototype.at`, `structuredClone`) need polyfills. Behaviour and CSS need fallbacks.
3. **Know what your tool leaves out.** Vite, esbuild and Oxc convert syntax only. For APIs use Babel's `preset-env` with `useBuiltIns: 'usage'` and a pinned `corejs` version, or `@vitejs/plugin-legacy` for genuinely old engines.
4. **Prefer detection to user agents**, loading the polyfill before the code that depends on it:

   ```js
   if (!('Temporal' in globalThis)) await import('temporal-polyfill/global');
   const { start } = await import('./app.js');
   start();
   ```

5. **Layer CSS**: working base first, then `@supports`. Unknown declarations are ignored, so plain fallback lines above need no query.
6. **Lint against the policy** with `eslint-plugin-compat`, and record exceptions together with their fallback.
7. **Show a readable message** below the floor, from a small ES5 inline script, instead of a blank page.

## Pitfalls

- **One unsupported token stops the whole file.** A regex lookbehind in a dependency was a parse error before Safari 16.4 and blanked entire apps; compilers do not rewrite it.
- **`node_modules` is often not transpiled.** The failure then comes from a library, not from your code.
- **An invalid selector in a comma list discards the complete rule.** Wrap it in `:is()` or split it.
- **`@supports` says that syntax parses**, not that the behaviour is right.
- **Playwright's WebKit is not iOS Safari.** It misses viewport, keyboard, autoplay and storage differences.
- **Never load polyfills from a third-party CDN.** The polyfill.io domain changed hands and served malware in 2024. Bundle them.
- **Global polyfills change behaviour for libraries that detect features.** Prefer ponyfills inside packages.
- **Raising the floor is a product decision.** Announce it, with numbers.

## Verify

- `npx es-check es2022 './dist/assets/*.js'` (your target) passes on the final output, dependencies included.
- Open the built site on the oldest supported iPhone and Android, on a device or a device cloud, and complete the main task.
- Override a feature to `undefined` before load and see the fallback working.
- Load the page one version below the floor: the message appears.
- After release, watch the error rate per browser for the change.

## References

- [Browserslist](https://github.com/browserslist/browserslist)
- [Baseline](https://developer.mozilla.org/en-US/docs/Glossary/Baseline/Compatibility)
- [core-js](https://github.com/zloirock/core-js)
- [Vite: browser compatibility](https://vite.dev/guide/build.html#browser-compatibility)
