---
name: configure-nuxt-rendering-and-data
description: Set per-route rendering in Nuxt 4 and fetch data once with correct keys, payload size, cookies and caching. Use when an API is called twice on load, data is undefined after navigation, "Incompatible options" warnings mention a shared key, one user's page is served to another through swr or isr, or a page should be static while an admin area stays client-only.
license: MIT
metadata:
  subcategory: frameworks
  technologies: nuxt, vue, nitro
  stage: implement
  level: mid
  environment: nuxt
  tools: nuxt devtools, nuxi, curl
  outputs: route rules, data composables, cache verification
  related: choose-web-rendering-strategy, structure-vue-composables-and-pinia, debug-hydration-mismatches, design-cache-invalidation-strategy
  version: '1.0'
  provenance: original
---

# Configure Nuxt rendering and data

End state: `routeRules` states how each URL group is rendered and cached, every request runs once per navigation, and no personalised response can enter a shared cache.

## Workflow

1. **Classify routes before writing rules.** Same HTML for everyone: `prerender`, `isr` or `swr`. Different per user: plain SSR. Behind login with no SEO need: `ssr: false`.

   ```ts
   export default defineNuxtConfig({
     routeRules: {
       '/': { prerender: true },
       '/blog/**': { isr: 3600 },
       '/products/**': { swr: 600 },
       '/admin/**': { ssr: false },
     },
   });
   ```

   `isr` uses the platform CDN on hosts that support it; elsewhere it behaves like `swr`, which caches in the Nitro server.
2. **Pick the fetch primitive by moment.** `useFetch` or `useAsyncData` in setup, for data the page needs to render. Bare `$fetch` in event handlers. `$fetch` in setup runs on the server and again during hydration.
3. **Name the key yourself** in shared composables: `useAsyncData(() => `user-${id.value}`, ...)`. An automatic key depends on the call site, so a wrapper composable gives every caller the same one, and two components calling the same URL get different ones.
4. **Pass the abort signal** from the handler's second argument to `$fetch` so superseded requests stop.
5. **Trim the payload** with `pick` or `transform`. The full response is still fetched on the server, but only the result is serialised into the HTML.
6. **Forward identity deliberately.** `useFetch('/api/me')` forwards cookies on internal calls. Inside `useAsyncData`, use `useRequestFetch()`; a plain `$fetch` during SSR arrives at your API anonymous.

## Pitfalls

- **`swr` or `isr` on a page that reads a session caches the first visitor's HTML for everyone.** Render the shared shell and load the personal part with `server: false`.
- **Same key, different options** (`deep`, `transform`, `pick`, `default`, `getCachedData`) warns and shares refs, so one component overwrites another's shape.
- **`data` is a `shallowRef` in Nuxt 4.** Mutating `data.value.items.push(x)` does not update the page. Replace the value, or set `deep: true`.
- **Without `await`, SSR still waits.** The keyword only changes whether code after it can rely on `data` and whether client navigation blocks.
- **`server: false` data is undefined through hydration** even when awaited. Render from `status`.
- **Refs at module scope** are shared by all SSR requests. Use `useState` or Pinia.
- **`nuxt generate` ships no server**, so `/api` routes return 404 in production.

## Verify

- View source: content present for SSR routes, only the shell for `ssr: false`.
- Load a page with the Network panel filtered to your API: no request on first load, exactly one after an in-app navigation.
- `curl -sI $URL` twice on cached routes and read the cache headers; repeat with two different session cookies and diff the bodies.
- Check the DevTools Payload tab size, then click through filters and Back to see that keyed data swaps correctly.

## References

- [Nuxt data fetching](https://nuxt.com/docs/4.x/getting-started/data-fetching)
- [Rendering modes and route rules](https://nuxt.com/docs/4.x/guide/concepts/rendering)
- [useAsyncData](https://nuxt.com/docs/4.x/api/composables/use-async-data)
