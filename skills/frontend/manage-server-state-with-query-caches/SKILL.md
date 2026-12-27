---
name: manage-server-state-with-query-caches
description: Configure TanStack Query (or a similar cache) with sensible keys, freshness, invalidation and server hydration so API data stays correct without global stores. Use when data refetches on every focus, an error takes seconds to appear, two components show different versions of a record, a list ignores a filter change, or prefetched data is fetched again in the browser. Not for write rollback; see implement-optimistic-updates-with-rollback.
license: MIT
metadata:
  subcategory: data
  technologies: tanstack-query, react, vue, svelte
  stage: implement
  level: mid
  environment: browser
  tools: tanstack query devtools, browser network panel
  outputs: query key factory, client defaults, invalidation map
  related: implement-optimistic-updates-with-rollback, choose-react-state-management, sync-url-state-with-ui, build-resilient-api-client, design-cache-invalidation-strategy
  version: '1.0'
  provenance: original
---

# Manage server state with query caches

End state: every query has a typed key that lists all its inputs, a freshness chosen from the data's real rate of change, and a write that invalidates it.

## Discover

Look for `useEffect` plus `fetch`, API responses held in Redux, and string keys typed by hand in several files. Open the query devtools on a busy screen: many entries that differ only by object identity, or one key used for different shapes, are the usual finds.

## Workflow

1. **Create key factories beside the fetchers** and pass options objects around, not strings:

   ```ts
   export const invoices = {
     all: ['invoices'] as const,
     list: (f: Filters) => queryOptions({
       queryKey: [...invoices.all, 'list', f],
       queryFn: ({ signal }) => api.invoices(f, signal),
       staleTime: 30_000,
     }),
   };
   ```

   Object key order does not matter, but every variable the function reads must be in the key.
2. **Set `staleTime` deliberately.** It is 0 by default, so each mount, window focus and reconnect refetches. Something between 20 and 60 seconds as a global default calms most apps; use `'static'` for constants that even invalidation should leave alone.
3. **Keep `gcTime` separate in your mind**: it is how long unused data stays in memory (5 minutes), not freshness.
4. **Limit retries by error type.** Three retries with exponential backoff run before an error is exposed, about 7 seconds. Do not retry 4xx.
5. **Invalidate by prefix after a write**, `invalidateQueries({ queryKey: invoices.all })`, and return that promise from `onSuccess` or `onSettled` if the form should stay pending until the list is fresh.
6. **Hydrate from the server** with a new `QueryClient` per request and a `staleTime` above 0, or the browser immediately refetches what it was just given.

## Pitfalls

- **A `fetch` that receives a 500 is a success** to the cache unless you throw on `!res.ok`.
- **Returning `undefined`** from the query function is an error. Return `null`.
- **`isPending` stays true for a disabled query**; use `isLoading` for spinners, or `skipToken` in place of `enabled` for type safety.
- **`initialData` counts as fresh real data** and suppresses the fetch for `staleTime`. For a list row standing in for a detail page use `placeholderData`.
- **Offline requests pause rather than fail** (`fetchStatus: 'paused'`), so a spinner never ends. This also hits LAN-only devices that report no connectivity; consider `networkMode: 'always'`.
- **Infinite queries refetch every loaded page in sequence.** Cap with `maxPages`.
- **Persisted caches vanish early** unless `gcTime` is at least the persister's `maxAge`, and they need a `buster` when response shapes change.
- **Logout must call `queryClient.clear()`**, otherwise the next account sees the previous one's data.
- **`select` runs again when its function identity changes**; define it outside the component.

## Verify

- Load a screen, wait, and switch tabs twice. The number of requests matches the freshness you chose.
- Change filters rapidly. Superseded requests are cancelled and the rows match the final filter.
- Edit a record in a detail view and go Back to the list: it is updated with no manual reload.
- Return a 404 and a 503 from a mock. The first shows its message at once, the second after retries.
- For SSR, the browser's first load issues no request for hydrated queries.

## References

- [Important defaults](https://tanstack.com/query/latest/docs/framework/react/guides/important-defaults)
- [Query keys](https://tanstack.com/query/latest/docs/framework/react/guides/query-keys)
- [Server rendering and hydration](https://tanstack.com/query/latest/docs/framework/react/guides/ssr)
- [Network mode](https://tanstack.com/query/latest/docs/framework/react/guides/network-mode)
