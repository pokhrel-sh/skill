---
name: build-offline-pwa-with-service-workers
description: Add a service worker that makes a web app load and work offline, updates safely and can be switched off remotely. Use when users are stuck on an old version, a deploy breaks with missing chunks, the app shows the browser's offline page, storage balloons from cached third-party files, or queued writes are lost. Not for native sync engines; see build-offline-first-mobile-sync.
license: MIT
metadata:
  subcategory: data
  technologies: service-workers, workbox, indexeddb, javascript
  stage: implement
  level: senior
  environment: browser
  tools: workbox, devtools application panel, playwright
  outputs: service worker, caching table, update flow, kill switch
  related: choose-browser-storage, implement-optimistic-updates-with-rollback, implement-idempotency-keys, shrink-javascript-bundles, build-offline-first-mobile-sync
  version: '1.0'
  provenance: original
---

# Build an offline PWA with service workers

End state: the shell and recent data open with no network, each deployment reaches every client within a day without breaking open tabs, and one release can remove the worker entirely.

## Workflow

1. **Prepare the kill switch before launch.** Keep this file ready to deploy at the same URL:

   ```js
   self.addEventListener('install', () => self.skipWaiting());
   self.addEventListener('activate', e => e.waitUntil((async () => {
     for (const k of await caches.keys()) await caches.delete(k);
     await self.registration.unregister();
     for (const c of await self.clients.matchAll({ type: 'window' })) c.navigate(c.url);
   })()));
   ```

   The worker's URL must never change or return 404 while a broken one is live.
2. **Serve `/sw.js` from the root with `Cache-Control: no-cache`.** Scope is limited to its directory unless `Service-Worker-Allowed` is sent.
3. **Assign a strategy by resource:**

   | Resource | Strategy |
   |---|---|
   | Hashed JS and CSS | Precache at install, cache first |
   | HTML navigations | Network first with a timeout of about 3 s, falling back to the cached shell |
   | API reads | Network first or stale-while-revalidate, with an "as of" time in the UI |
   | Images | Cache first with an entry limit |
   | Auth, payments, analytics | Network only |

4. **Control updates.** Let the new worker wait, show "Update available", and on acceptance post a message that calls `skipWaiting()`, then reload once on `controllerchange`.
5. **Queue writes in IndexedDB** with an idempotency key, then replay on `online`, on start and on focus. Background Sync is Chromium only, so treat it as a bonus.
6. **Enable navigation preload** for network-first HTML, so worker start-up does not delay TTFB.

## Pitfalls

- **Unconditional `skipWaiting()` with lazy-loaded chunks** puts new code in charge of an old page, which then requests files that no longer exist.
- **Precaching everything** makes first-time visitors download the entire app. Precache the shell and add routes on use.
- **`cache.addAll` is atomic**: one 404 aborts the installation, and the old version stays forever with only a console message.
- **Opaque cross-origin responses may be error pages** and are padded heavily in quota accounting, about 7 MB each in Chromium. Request with CORS.
- **`navigator.onLine === true` proves only a network interface.** Decide by request outcome.
- **A redirected response cannot satisfy a navigation**, so caching `/` when it redirects to `/home` fails offline.
- **Personal API responses stay in Cache Storage after logout.** Delete those caches at that point.
- **Video needs range requests.** Cached full responses do not play in Safari without the Workbox range plugin.
- **Development on localhost leaves workers behind** that intercept other projects on the same port.

## Verify

- Load once, stop the server process (stronger than DevTools "Offline"), then reload, open a deep link and submit a change.
- Deploy version N+1 with a tab open on N. The old tab keeps working through lazy routes, offers the update, and lands on N+1 after one reload.
- Deploy the kill switch to staging and confirm `navigator.serviceWorker.getRegistrations()` is empty after a visit.
- Send the same queued write twice; the server records it once.
- Install on iOS and Android, relaunch in airplane mode, and check the start URL.

## References

- [Service worker lifecycle](https://web.dev/articles/service-worker-lifecycle)
- [Workbox: caching strategies](https://developer.chrome.com/docs/workbox/caching-strategies-overview)
- [Workbox: handling updates](https://developer.chrome.com/docs/workbox/handling-service-worker-updates)
- [Service Workers specification](https://www.w3.org/TR/service-workers/)
