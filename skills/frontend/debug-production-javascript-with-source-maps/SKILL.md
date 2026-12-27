---
name: debug-production-javascript-with-source-maps
description: Turn minified production stack traces into original source by generating, storing and matching source maps without publishing your code. Use when errors read "t is not a function at a.js:1:48213", the error tracker shows wrong lines, only "Script error." arrives, source maps are publicly downloadable, or a bug reproduces only in the minified build.
license: MIT
metadata:
  subcategory: quality
  technologies: source-maps, vite, nextjs, nodejs
  stage: debug
  level: mid
  environment: browser
  tools: chrome devtools, node, error tracker cli
  outputs: private source map pipeline, symbolicated stack, reproduced bug
  related: handle-browser-compatibility-and-polyfills, handle-react-suspense-and-error-boundaries, shrink-javascript-bundles, record-performance-traces-in-devtools
  version: '1.0'
  provenance: original
---

# Debug production JavaScript with source maps

End state: every deployed bundle has a map stored privately and matched by an exact identifier, and any reported position resolves to a file, line and function.

## Workflow

### Set up

1. **Generate maps without the public comment**: Vite `build.sourcemap: 'hidden'`, webpack `devtool: 'hidden-source-map'`. In Next.js, `productionBrowserSourceMaps: true` serves them publicly, so prefer the tracker's plugin, which uploads and then deletes them.
2. **Upload from the job that builds the deployed files.** Building again in another job gives different hashes.
3. **Match by debug ID rather than by release and URL** where available. It embeds one identifier in both bundle and map (Turbopack: `turbopack.debugIds: true`), which survives CDN path changes.
4. **Delete `*.map` from the artefact** before publishing.
5. **Retain maps for as long as old bundles can be running.** Tabs stay open for weeks.

### Resolve one position

Browser columns are 1-based. Node's built-in `SourceMap.findOrigin` accepts those directly:

```js
// node resolve.mjs dist/assets/main.js.map 1 48213
import { readFileSync } from 'node:fs';
import { SourceMap } from 'node:module';
const [, , file, line, col] = process.argv;
const { fileName, lineNumber, columnNumber, name } =
  new SourceMap(JSON.parse(readFileSync(file, 'utf8'))).findOrigin(+line, +col);
console.log(`${fileName}:${lineNumber}:${columnNumber}`, name ?? '');
```

Or in DevTools open the minified file, right-click in the source, and choose "Add source map" with a local `file://` or private URL.

### Reproduce

1. Run the production build locally with maps on.
2. Use Local Overrides to insert logging into the live bundle, which changes your browser only.
3. Break on it: a conditional breakpoint, or "Pause on uncaught exceptions".

## Pitfalls

- **"Script error." with no stack** means the script is cross-origin. Add `crossorigin="anonymous"` to the tag *and* `Access-Control-Allow-Origin` on the CDN. Doing only the first stops the script from loading.
- **Lines slightly wrong everywhere** usually means a later step changed the file: a CDN minifier, an injected banner, or an obfuscator that made no map of its own.
- **Reported function names are minified** even when positions resolve. The name in the map belongs to the token, not to the enclosing function.
- **Bug only in production?** Suspect code that relies on `Function.name` or class names, a wrong `sideEffects` flag, dead-code removal through `NODE_ENV`, or changed CSS order, before suspecting the minifier.
- **`sourcesContent` holds your complete source**, comments included. A public map is a publication.
- **Async stacks stop at timers and events.** Attach the original error with `new Error(msg, { cause })`.
- **Extensions and in-app browsers inject scripts** whose frames never resolve. Filter by origin.

## Verify

- Ship a hidden test route that throws in a known file and line. The tracker displays precisely this location within minutes.
- `curl -sI "$ASSET_URL.map"` returns 404, and `curl -s "$ASSET_URL" | tail -c 200` contains no `sourceMappingURL`.
- Resolve the same position with the Node script and with the tracker; they agree.
- Throw from a lazy chunk and from a worker as well, since they are commonly forgotten in upload globs.

## References

- [ECMA-426 source map specification](https://tc39.es/ecma426/)
- [Node.js: SourceMap class](https://nodejs.org/api/module.html#class-modulesourcemap)
- [Chrome DevTools: debug original code](https://developer.chrome.com/docs/devtools/javascript/source-maps)
- [Vite build.sourcemap](https://vite.dev/config/build-options.html#build-sourcemap)
