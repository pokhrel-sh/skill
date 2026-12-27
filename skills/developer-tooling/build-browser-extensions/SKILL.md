---
name: build-browser-extensions
description: Build Manifest V3 extensions for Chrome, Firefox and Safari whose service worker survives termination and whose permissions pass store review. Use when background state disappears after 30 seconds, when onMessage gets undefined, when Firefox ignores service_worker, when an update disables the extension pending approval, or when migrating from Manifest V2.
license: MIT
metadata:
  subcategory: maintenance
  technologies: javascript, typescript, chrome extensions, webextensions
  stage: implement
  level: mid
  environment: browser
  tools: chrome for testing, web-ext, playwright
  outputs: cross-browser manifest, service worker, permission rationale, end-to-end tests
  related: publish-packages-to-npm-and-pypi, handle-browser-compatibility-and-polyfills, find-browser-memory-leaks, build-automation-with-devtools-protocol
  version: '1.0'
  provenance: original
---

# Build browser extensions

End state: the extension behaves the same whether its worker has just started or been running, asks only for access it can justify, and one codebase packages for each store.

## Workflow

1. **Design permissions first.** Prefer `activeTab` with `scripting`, which shows no install warning and grants the current tab on a user gesture. Put other sites in `optional_host_permissions` and request them at the moment of use. Adding a permission that triggers a new warning disables the extension for existing users until they accept.
2. **Treat the background as stateless.** Chrome stops the service worker after 30 seconds without events or API calls, and any single event after 5 minutes. Keep short-lived state in `storage.session` (memory only, hidden from content scripts by default) and durable state in `storage.local`.
3. **Register all listeners synchronously** at the top level of the worker. One added after an `await` is absent when the browser wakes the worker for that event, and the event is lost.
4. **Schedule with `alarms`**, not `setInterval`. The minimum period is 30 seconds. Recreate missing alarms at startup, because they are not guaranteed to survive a restart.
5. **Write one manifest per target** from a shared base:

   ```json
   {
     "manifest_version": 3,
     "name": "Example",
     "version": "1.0.0",
     "permissions": ["activeTab", "scripting", "storage"],
     "background": { "service_worker": "bg.js", "scripts": ["bg.js"] },
     "browser_specific_settings": {
       "gecko": {
         "id": "example@example.org",
         "strict_min_version": "140.0",
         "data_collection_permissions": { "required": ["none"] }
       }
     }
   }
   ```

   Firefox has no extension service worker and uses `scripts`; Chrome 121 and later ignores that key. Firefox needs the `id` to sign a V3 extension, and the data collection declaration for new submissions.
6. **Validate every message.** In the worker, check `sender.id` and `sender.tab`, and treat content-script input as hostile, since the page can influence it. Do privileged fetches in the worker, against an allowlist of hosts.
7. **Bundle all code.** Stores reject remotely hosted scripts and `eval`. Fetching data or configuration is acceptable.

## Decisions

- **`browser` or `chrome`?** From Chrome 148 the `browser` namespace exists natively with promise-returning `onMessage` listeners. Set `minimum_chrome_version` to 148 and use it everywhere, or keep the polyfill for older users.
- **Need a DOM in the background?** Chrome requires an offscreen document; Firefox's background page has one already.
- **Safari**: convert with Apple's `safari-web-extension-converter` in Xcode. It ships inside a signed app.

## Pitfalls

- **`sendResponse` arrives as undefined.** For an asynchronous reply through the callback, the listener must return literal `true`. An `async` listener returns a promise, which older Chrome versions ignore.
- **DevTools keeps the worker alive**, so termination bugs vanish while you debug.
- **"Extension context invalidated"** comes from old content scripts still in open tabs after an update. Catch it and ask for a reload.
- **Content scripts share the DOM, not JavaScript variables.** Reading a page global needs a script in the `MAIN` world, which has no extension APIs and which the page can tamper with.
- **`web_accessible_resources` for `<all_urls>`** lets any site detect your users. Restrict `matches`.
- **Manifest V2 is gone from Chrome**: disabled in 2025, and the last items were removed from the store in August 2026.

## Verify

- Stop the worker at `chrome://serviceworker-internals`, then trigger each feature with DevTools closed.
- Automate with Playwright's persistent context on Chromium or Chrome for Testing. Branded Chrome no longer accepts `--load-extension`.
- `npx web-ext lint` and `npx web-ext run` for Firefox.
- Upgrade from the store version in a real profile, and confirm that no permission prompt appears and that stored data migrates.

## References

- [Extension service worker lifecycle](https://developer.chrome.com/docs/extensions/develop/concepts/service-workers/lifecycle)
- [The browser namespace](https://developer.chrome.com/docs/extensions/develop/concepts/browser-namespace)
- [MDN: background manifest key](https://developer.mozilla.org/en-US/docs/Mozilla/Add-ons/WebExtensions/manifest.json/background)
- [Chrome Web Store program policies](https://developer.chrome.com/docs/webstore/program-policies/policies)
