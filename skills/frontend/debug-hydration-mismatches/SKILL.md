---
name: debug-hydration-mismatches
description: Track down why server HTML differs from the first client render and fix the cause without blanket suppression. Use when the console shows "Hydration failed because the server rendered HTML didn't match the client", "Hydration node mismatch" in Vue, NG0500 in Angular, content flickers on load, or the error appears only in production, one time zone or one browser.
license: MIT
metadata:
  subcategory: rendering
  technologies: react, vue, svelte, nextjs, nuxt
  stage: debug
  level: mid
  environment: browser
  tools: browser devtools, curl, playwright
  outputs: identified divergent node, fix, regression test
  related: stream-server-rendered-html, handle-react-suspense-and-error-boundaries, implement-dark-mode-and-theming, internationalize-frontend-with-icu-messages
  version: '1.0'
  provenance: original
---

# Debug hydration mismatches

End state: the first client render reproduces the server's markup for every locale, time zone and extension-free browser, and the remaining intentional differences are marked individually.

## Workflow

1. **Get the diff.** React 19 prints the differing node in development. For Vue production builds define `__VUE_PROD_HYDRATION_MISMATCH_DETAILS__` as true temporarily.
2. **Split the search in half**: is the *delivered* HTML what the server produced? Compare the renderer's output with `curl -s $URL` through the CDN, then with view-source. If it changed in transit, the application is innocent.
3. **Match the symptom to a cause:**

   | Pattern | Likely cause |
   |---|---|
   | A date or number differs | Server time zone or ICU locale differs from the browser |
   | Only some users | Extension edits, stored preference read during render, A/B bucket |
   | Only production | CDN minifier, email obfuscation, or a cached page from an older build |
   | Whole section shifted | Invalid nesting such as `<div>` in `<p>`, or `<tr>` without `<tbody>` |
   | iOS only, around phone numbers | Safari turned digits into links |
   | Ids or random keys | `Math.random()`, counters, `Date.now()` in render |

4. **Reproduce the environment** instead of guessing: `TZ=Pacific/Auckland` for the server and Playwright's `timezoneId` and `locale` for the browser. A test where both are UTC never fails.
5. **Fix by category**
   - Send the server's value along: pass `now`, `timeZone` and `locale` as data and format with explicit options.
   - Use `useId` (React, Vue 3.5) for generated ids.
   - Preferences: read a cookie on the server, or set an attribute with an inline script before paint.
   - Browser-only widgets: React 19.3 `use(browser())` under `<Suspense>`, `<ClientOnly>` in Nuxt, `client:only` in Astro.
   - iOS: `<meta name="format-detection" content="telephone=no">`.
   - Edge rewriting: turn off HTML minification and email obfuscation for the app.

## Pitfalls

- **`suppressHydrationWarning` works one level deep** and covers text and attributes of that element only. It also leaves the server's stale text in place.
- **`typeof window !== 'undefined'` in render causes the bug**, as both branches are legitimate but different.
- **React discards server HTML up to the nearest Suspense boundary** and renders again in the browser, so the cost is layout shift and lost input, not merely a console line. Smaller boundaries contain it.
- **Svelte 5 does not repair `{@html}` or `<img src>` differences**; the server version stays on screen.
- **`toLocaleString()` without arguments** depends on the host. Two Node versions can even use different space characters before "PM".
- **Extensions inject attributes on `<html>` and `<body>`**, producing reports you cannot fix. Filter these in error tracking after confirming in a clean profile.

## Verify

- Run the page in Playwright across two time zones and two locales, collecting console errors; the list is empty.
- Type into an input before hydration completes on a throttled CPU. The text survives.
- Record the load with "Layout shift regions" on: nothing repaints at hydration.
- Count `onRecoverableError` reports for a day after release.

## References

- [React hydrateRoot](https://react.dev/reference/react-dom/client/hydrateRoot)
- [Next.js: react-hydration-error](https://nextjs.org/docs/messages/react-hydration-error)
- [Vue hydration mismatch](https://vuejs.org/guide/scaling-up/ssr.html#hydration-mismatch)
