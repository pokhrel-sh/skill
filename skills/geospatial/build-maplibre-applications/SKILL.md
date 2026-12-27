---
name: build-maplibre-applications
description: Build interactive MapLibre GL JS maps with correct lifecycle, sources, feature state and large-data handling, including the v6 ESM-only change. Use when layers vanish after setStyle, a React map leaks WebGL contexts, unpkg maplibre-gl.js gives 404 or ERR_PACKAGE_PATH_NOT_EXPORTED, or GeoJSON updates stutter. Not for colours and labels; see design-map-styles-and-cartography.
license: MIT
metadata:
  subcategory: maps
  technologies: maplibre, javascript, typescript, react
  stage: implement
  level: mid
  environment: browser
  tools: npm, browser devtools
  outputs: map component, layer and event wiring, performance check
  related: design-map-styles-and-cartography, serve-maps-with-pmtiles, build-vector-tiles-with-tippecanoe, serve-raster-tiles-and-cogs
  version: '1.0'
  provenance: original
---

# Build MapLibre applications

End state: one map instance per view that is always released, application layers that survive style changes, and smooth panning at the real data size.

## Discover

- `npm ls maplibre-gl` first. Examples for v5 do not run unchanged on v6, and wrappers such as react-map-gl pin their own range.
- Check how the page loads it. v6 publishes ES modules only: `maplibre-gl.mjs` with a module script, no UMD file, no default export and no separate CSP build.

## Workflow

1. **Import and set the worker.** `import {Map, setWorkerUrl} from 'maplibre-gl'`. Loading from a CDN finds the worker by itself; bundlers need one `setWorkerUrl()` call, with the snippet for each bundler in the installation guide.
2. **Create once, remove always.**

   ```javascript
   useEffect(() => {
     const map = new Map({container: ref.current, style: styleUrl, center: [-71.06, 42.36], zoom: 11});
     map.on('style.load', () => addAppLayers(map));
     mapRef.current = map;
     return () => map.remove();
   }, []);
   ```

3. **Add your sources and layers on `style.load`, not `load`.** `load` fires once; `style.load` also fires after `setStyle` replaces the style and discards what you added.
4. **Pick a data path by size.** Up to a few MB, GeoJSON; change it with `updateData` diffs, not a full `setData`. Beyond that, vector tiles.
5. **Draw many markers as a symbol or circle layer.** `Marker` creates a DOM element each and becomes slow in the hundreds.
6. **Highlight with feature state**, not by rebuilding filters: `setFeatureState({source, sourceLayer, id}, {hover: true})`. Ids must exist, or set `promoteId` on the source.

## Pitfalls

- **Coordinates are `[lng, lat]` everywhere.** A swapped centre either throws "Invalid LngLat latitude value" or shows a plausible wrong place.
- **Browsers cap live WebGL contexts**, commonly at about 16. Skipped `map.remove()` calls make the oldest map go blank, often in a component unrelated to the leak.
- **`queryRenderedFeatures` sees only what is drawn**, in loaded tiles, and returns a feature once per tile it crosses. Deduplicate by id and never use it to count data.
- **Containers sized after creation** leave a 300-pixel canvas. Call `map.resize()` when a tab or drawer opens.
- **v6 keeps nested GeoJSON properties as objects.** Old `JSON.parse(feature.properties.x)` now throws `"[object Object]" is not valid JSON`.
- **v6 needs WebGL2** and throws `GPUInitializationError` from the constructor. Catch it and show a static fallback.
- **`styleimagemissing` no longer resolves images in v6**; use `setMissingStyleImageResolver`.
- **`addProtocol` is global.** Register it at module level, because React strict mode mounts twice.
- **Pin a major version on CDNs.** A page on `@latest` turned blank when v6 removed the old bundle.

## Verify

- Mount and unmount the map 20 times and confirm with a heap snapshot that no `Map` instances remain.
- Switch the style twice, then check that application layers, hover and popups still work.
- Profile a pan with production data on a mid-range phone; look for long tasks from `setData`.
- Move by keyboard only, and confirm that the information in popups is also reachable outside the canvas.
- Run with the production Content-Security-Policy. The worker needs `worker-src 'self'`, plus `blob:` when the library comes from another origin.

## References

- [MapLibre GL JS: v5 to v6 migration](https://github.com/maplibre/maplibre-gl-js/blob/main/docs/guides/v5-to-v6-migration-guide.md)
- [MapLibre GL JS: Map API](https://maplibre.org/maplibre-gl-js/docs/API/classes/Map/)
- [MapLibre GL JS: large GeoJSON guide](https://maplibre.org/maplibre-gl-js/docs/guides/large-data/)
