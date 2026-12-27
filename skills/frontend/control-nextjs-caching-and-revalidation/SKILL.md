---
name: control-nextjs-caching-and-revalidation
description: Make Next.js 15 and 16 App Router data fresh exactly when intended using Cache Components, cacheLife, tags and the previous fetch-based model. Use when pages show stale data after a mutation, revalidateTag has no visible effect, a build fails with a blocking-prerender or "use cache" timeout error, everything became dynamic after an upgrade, or cached data differs between instances.
license: MIT
metadata:
  subcategory: nextjs
  technologies: nextjs, react
  stage: debug
  level: senior
  environment: next.js app router
  tools: next cli, curl, browser network panel
  outputs: per-route caching table, tagged data functions, invalidation tests
  related: secure-nextjs-server-actions, structure-react-server-components, choose-web-rendering-strategy, design-cache-invalidation-strategy, migrate-nextjs-pages-to-app-router
  version: '1.0'
  provenance: original
---

# Control Next.js caching and revalidation

End state: a table lists each route's data with its lifetime, its tag and the write that invalidates it, and tests confirm both the hit and the invalidation.

## Discover

`npx next --version`, then read the Next config. The rules differ completely:

- **`cacheComponents: true`** (16+, on in new apps): nothing is cached unless marked `'use cache'`; uncached reads must sit under `<Suspense>`.
- **Flag absent**: the previous model. `fetch` is uncached by default since 15, `unstable_cache` covers non-fetch calls, and segment exports such as `revalidate` and `dynamic` apply.

Do not mix advice between the two. Enabling the flag is a migration, not a rename.

## Workflow

1. **Cache at the data function** and state its life and tags there:

   ```ts
   import { cacheLife, cacheTag } from 'next/cache';

   export async function getPost(slug: string) {
     'use cache';
     cacheLife('hours');
     cacheTag('posts', `post-${slug}`);
     return db.post.findUnique({ where: { slug } });
   }
   ```

2. **Read cookies, headers and params outside** the cached function and pass values in. Arguments and captured variables become the cache key.
3. **Choose the invalidation by who is waiting:**

   | Need | Call |
   |---|---|
   | The author must see their own write | `updateTag(tag)`, Server Actions only |
   | Everyone else may see it shortly | `revalidateTag(tag, 'max')` |
   | Webhook must purge now | `revalidateTag(tag, { expire: 0 })` in a Route Handler |
   | Uncached state changed on this page | `refresh()` |

4. **Choose storage.** Runtime `'use cache'` entries are in memory per instance, so serverless deployments may rarely hit. Use `'use cache: remote'` or a configured cache handler where hit rate justifies the round trip.
5. **Stay patched.** Several 2026 advisories concern cross-user or cross-param leaks in `use cache`; check the installed version against the advisory list before caching anything user-specific.

## Pitfalls

- **One-argument `revalidateTag` is deprecated in 16.** Adding `'max'` changes behaviour as well as the signature: the next reader still gets the stale copy, and the action no longer refreshes the open page.
- **Short lives drop out of the static shell.** `revalidate: 0` or `expire` under 5 minutes makes a dynamic hole; `cacheLife('seconds')` is the only preset affected.
- **The `default` profile revalidates after 15 minutes and never expires.** Name a profile everywhere.
- **"took too long during prerendering" after 54 seconds** means an unresolved `params` or `cookies()` promise was passed into a cached function. Await it first.
- **Custom errors lose their class and fields** when thrown inside a cached function. Return `{ ok: false, code }` for expected failures.
- **Tags over 256 characters are silently never attached.**
- **`next dev` misleads.** Always judge with `next build && next start`.

## Verify

- `NEXT_PRIVATE_DEBUG_CACHE=1 npm run start`, request the page twice, and read hit and miss lines for each function.
- In a browser, edit the record through the UI: the current page, a second tab after reload, and Back navigation all show the new value as designed.
- Call the webhook route, then `curl` the page twice against two instances.
- Sign in as two users in separate profiles and compare the rendered HTML for leaked data.

## References

- [Caching with Cache Components](https://nextjs.org/docs/app/getting-started/caching)
- [cacheLife](https://nextjs.org/docs/app/api-reference/functions/cacheLife)
- [revalidateTag](https://nextjs.org/docs/app/api-reference/functions/revalidateTag)
- [Caching without Cache Components](https://nextjs.org/docs/app/guides/caching-without-cache-components)
