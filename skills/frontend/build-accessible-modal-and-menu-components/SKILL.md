---
name: build-accessible-modal-and-menu-components
description: Build dialogs, popovers and menus on native dialog and popover primitives with correct focus, dismissal, naming and keyboard behaviour. Use when focus escapes behind a modal, Escape closes the wrong layer, a toast cannot be clicked over a dialog, a dropdown full of links has role="menu", or hand-written focus traps keep breaking.
license: MIT
metadata:
  subcategory: quality
  technologies: html, css, javascript, aria
  stage: implement
  level: mid
  environment: browser
  tools: browser accessibility tree, axe, voiceover, nvda
  outputs: dialog and menu components, interaction tests
  related: implement-focus-management-in-spas, design-keyboard-interaction-models, test-with-screen-readers, debug-css-stacking-and-overflow, write-accessible-names-and-alt-text
  version: '1.0'
  provenance: original
---

# Build accessible modal and menu components

End state: overlays open with focus in a sensible place, keep the page behind unreachable, close one layer per Escape press, and return focus to what opened them.

## Decisions

| Need | Element |
|---|---|
| Must be answered before continuing | `<dialog>` with `showModal()` |
| Extra controls or details, page still usable | `popover="auto"` |
| Commands acting on something, app style | Button plus `role="menu"` in a popover |
| Navigation links under a button | Plain list of links in a popover, no menu role |
| Choosing a value | `<select>` or a combobox, not a menu |
| Hint on hover and focus | Tooltip, never containing interactive content |

An established headless library is a good answer for menus and comboboxes. Native elements suffice for dialogs.

## Workflow

### Dialog

```html
<button type="button" id="open">Delete project</button>
<dialog id="confirm" aria-labelledby="t" aria-describedby="d">
  <h2 id="t">Delete "Atlas"?</h2>
  <p id="d">This removes 14 files. It cannot be undone.</p>
  <form method="dialog">
    <button value="cancel" autofocus>Cancel</button>
    <button value="delete">Delete</button>
  </form>
</dialog>
<script>
  const dlg = document.getElementById('confirm');
  document.getElementById('open').onclick = () => dlg.showModal();
  dlg.addEventListener('close', () => { if (dlg.returnValue === 'delete') removeProject(); });
</script>
```

1. `showModal()` supplies the top layer, inert background, Escape and focus return. Do not add a second focus trap.
2. Choose initial focus: the least destructive action for confirmations, the first field for forms, the heading (`tabindex="-1"`) for long text.
3. For click-outside, set `closedby="any"`. It reached the last major engine only in December 2026, so keep a backdrop click handler as a fallback, and leave it off where typed input could be lost.
4. Lock background scroll with `html:has(dialog:modal) { overflow: hidden; scrollbar-gutter: stable; }`.

### Command menu

1. The trigger is a `<button>` with `aria-haspopup="menu"` and `aria-expanded`.
2. Opening moves focus to the first item. Arrow keys move, Home and End jump, letters jump by name, Escape closes and restores focus, Tab closes and moves on.
3. Items use `role="menuitem"` with one item in the tab order at a time.
4. Position with CSS anchor positioning where supported (all engines since December 2026), otherwise a positioning library.

## Pitfalls

- **`dialog.show()` and the `open` attribute are not modal**: no backdrop, no inertness, no Escape.
- **While a modal is open everything outside it is inert, top layer included.** A toast rendered in `<body>` is visible but cannot be clicked or read. Render it inside the dialog.
- **Removing the dialog from the DOM instead of calling `close()`** skips focus return and leaves the user at `<body>`.
- **If the opener no longer exists** after a deletion, focus the next row or the list heading.
- **`role="menu"` puts screen readers in a mode where Tab and headings do not work.** On site navigation that is a regression.
- **Exit animations need `transition-behavior: allow-discrete`** on `display` and `overlay`; otherwise the element disappears at once.
- **On touch screens the virtual keyboard** covers bottom-aligned actions. Test with it open.

## Verify

- Keyboard only: open, Tab through and beyond the last control, Escape, and check `document.activeElement` is the opener.
- Open a menu inside a dialog and press Escape twice. The menu closes first, then the dialog.
- With VoiceOver and NVDA: name and role are announced on opening, and browse mode cannot reach the page behind.
- At 400% zoom all actions are reachable by scrolling inside the dialog.

## References

- [`<dialog>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/dialog)
- [Popover API](https://developer.mozilla.org/en-US/docs/Web/API/Popover_API)
- [APG: dialog (modal) pattern](https://www.w3.org/WAI/ARIA/apg/patterns/dialog-modal/)
- [APG: menu button pattern](https://www.w3.org/WAI/ARIA/apg/patterns/menu-button/)
