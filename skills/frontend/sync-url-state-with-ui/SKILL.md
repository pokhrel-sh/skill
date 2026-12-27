---
name: sync-url-state-with-ui
description: Keep filters, tabs, sorting, pagination and selection in the URL so links, Back, reload and server rendering all agree. Use when Back skips past filters or steps through every keystroke, shared links open the default view, "history.replaceState() more than 100 times" is thrown, invalid query strings crash the page, or useSearchParams forces client rendering.
license: MIT
metadata:
  subcategory: data
  technologies: nextjs, react, nuqs, typescript
  stage: implement
  level: mid
  environment: browser
  tools: browser devtools, playwright
  outputs: search param schema, sync hook, navigation tests
  related: choose-react-state-management, manage-server-state-with-query-caches, implement-technical-seo-for-spas, implement-cursor-pagination
  version: '1.0'
  provenance: original
---

# Sync URL state with the UI

End state: the URL is the only owner of shareable view state, everything on screen derives from it, and Back returns to the view the user thinks of as previous.

## Decisions

| Interaction | History |
|---|---|
| Open an item, change tab, go to a page | `push` |
| Typing, sliders, sort direction, toggling columns | `replace` |
| Filter panel with an Apply button | One `push` on Apply |

Not for the URL: unsaved text, hover and expansion details, secrets, and personal data, since query strings reach logs, analytics and `Referer` headers.

## Workflow

1. **Define a schema per page** that parses strings to typed values with a default for anything invalid:

   ```ts
   const Search = z.object({
     q: z.string().max(200).catch(''),
     page: z.coerce.number().int().min(1).catch(1),
     sort: z.enum(['date', 'name']).catch('date'),
   });
   const parse = (sp: URLSearchParams) => Search.parse(Object.fromEntries(sp));
   ```

   Use `sp.getAll()` for repeated keys; `Object.fromEntries` keeps only the last.
2. **Read from the URL and write to the URL.** Do not copy it into `useState` and synchronise with effects; that arrangement loops or lags.
3. **Omit defaults when writing** and serialise keys in a fixed order, so one view has one URL and one cache entry.
4. **Reset dependants**: changing a filter removes `page` and any cursor in the same update.
5. **Handle text input with a local value plus a debounced write**, and update the local value when the URL changes from outside.
6. **Choose the right writer.** In the Next.js App Router, `window.history.replaceState` updates `useSearchParams` without a server round trip; `router.replace` re-runs server components. `nuqs` wraps both as `shallow: true` (default) and `shallow: false`.
7. **Render real links** for pagination and tabs, so new-tab, copy-link and crawling work.

## Pitfalls

- **Browsers rate-limit history calls.** Safari throws `SecurityError` after about 100 in a short window, so a slider writing on each event breaks the page. Throttle.
- **Two updates in one tick clobber each other** when each starts from the same old `URLSearchParams`. Use a functional updater or a library that batches.
- **`useSearchParams` in a statically rendered Next.js page** needs a Suspense boundary, and what is inside is absent from the static HTML.
- **`+` means a space** in query strings. Hand-built URLs with emails or phone numbers lose it; build with `URLSearchParams`.
- **Large filters exceed practical limits** of around 2,000 characters in chat tools and proxies. Store the filter on the server and link by id.
- **Renaming a parameter breaks saved links.** Accept the old name and redirect.
- **Faceted URLs multiply crawlable pages.** Decide on canonicals or `noindex`.

## Verify

- Set four filters, copy the URL into a private window: identical rows, inputs and tab.
- Type a ten-letter query, open a result, press Back once. The search view returns with text intact.
- Request `?page=-3&sort=drop` and `?page=1&page=2`; both render something sensible with status 200.
- Drag the slider for ten seconds in Safari with no console error.
- Fetch the URL with `curl` and check that server-rendered rows match the filter.

## References

- [URLSearchParams](https://developer.mozilla.org/en-US/docs/Web/API/URLSearchParams)
- [Next.js: native History API](https://nextjs.org/docs/app/getting-started/linking-and-navigating#native-history-api)
- [nuqs options](https://nuqs.dev/docs/options)
