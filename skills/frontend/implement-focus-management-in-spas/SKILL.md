---
name: implement-focus-management-in-spas
description: Move focus and announce changes correctly when a single-page app navigates, deletes items, loads content or shows errors. Use when screen reader users hear nothing after clicking a link, focus jumps to the top or vanishes after an action, Tab starts from the wrong place on a new route, or focus outlines were removed. For dialogs see build-accessible-modal-and-menu-components.
license: MIT
metadata:
  subcategory: quality
  technologies: javascript, react, vue, aria
  stage: implement
  level: mid
  environment: browser
  tools: screen reader, playwright, browser devtools
  outputs: route focus handler, live region, focus tests
  related: build-accessible-modal-and-menu-components, test-with-screen-readers, design-keyboard-interaction-models, audit-wcag-2-2-conformance
  version: '1.0'
  provenance: original
---

# Implement focus management in SPAs

End state: after any change the user started, `document.activeElement` is a visible element near the result, and changes the user did not start are announced without moving focus.

## Discover

Run this, then use the app by keyboard only. Every `BODY` line marks a place where focus was lost:

```js
setInterval(() => {
  if (window.__f !== document.activeElement) { window.__f = document.activeElement; console.log(window.__f.tagName, window.__f); }
}, 200);
```

Find out what the router already does. Next.js announces route changes itself (document title, then `<h1>`, then path) but does not move focus to the new content, and duplicating the announcement makes it speak twice.

## Decisions

| Event | Response |
|---|---|
| Route change | Update `document.title`, focus the `<h1>` or `<main>` with `tabindex="-1"` |
| Only the query changed (filter, sort) | Leave focus; announce "24 results" politely |
| Item deleted | Focus the next item, else the previous, else the list heading |
| Inline edit saved | Focus the button that opened the editor |
| Submit failed | Focus the error summary or first invalid field |
| Content appended by "Load more" | Focus the first new item |
| Background update | Announce; never move focus |

## Workflow

1. **Handle routes in one place**, after the new view has rendered:

   ```js
   export function onRouteRendered() {
     const target = document.querySelector('main h1') ?? document.querySelector('main');
     target.setAttribute('tabindex', '-1');
     target.focus({ preventScroll: true });
   }
   ```

2. **Skip the first load.** The browser already begins at the top and announces the title.
3. **Provide one live region** present in the initial HTML, `role="status"`, and change its text. Clear it after a second or so, which lets identical messages be spoken again.
4. **On Back, restore** the element that was activated, by storing its id in history state. Returning users to the top of a long list is the commonest complaint.
5. **Offer a skip link** and make its target focusable.
6. **Style focus once** with `:focus-visible`, at least 2 px thick with 3:1 contrast, plus `scroll-margin-top` to clear sticky headers.

## Pitfalls

- **Focusing before content exists** fails without an error. In React run it from an effect keyed on the pathname, inside the region that suspends, not in the layout above it.
- **A live region inserted together with its text** is often ignored. The container must exist first.
- **`display: none` or `hidden` on the live region** silences it. Use the visually hidden pattern.
- **Disabling the button that was just clicked** drops focus to `<body>` in several browsers. Prefer `aria-disabled` and ignore repeated clicks.
- **Re-keying a list** remounts the focused row. Focus loss after a refetch is usually a `key` problem.
- **The Navigation API's `intercept()` resets focus itself** to the first `autofocus` element or `<body>`. Set `focusReset: 'manual'` if you manage it.
- **`tabindex` above 0** reorders the whole page, and `autofocus` on search fields skips the heading for screen reader users.

## Verify

- In Playwright, click a link and assert `await expect(page.locator('main h1')).toBeFocused()`; press Tab and assert the first control within `main` is focused.
- With VoiceOver on Safari and NVDA on Firefox, navigate three routes: each new title or heading is spoken once.
- Delete the first, a middle and the last item, checking focus each time.
- Tab through a page with a sticky header; the focused element is never hidden beneath it.

## References

- [WCAG 2.4.3 Focus Order](https://www.w3.org/WAI/WCAG22/Understanding/focus-order.html)
- [WCAG 4.1.3 Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html)
- [Next.js accessibility: route announcements](https://nextjs.org/docs/architecture/accessibility)
- [NavigateEvent.intercept()](https://developer.mozilla.org/en-US/docs/Web/API/NavigateEvent/intercept)
