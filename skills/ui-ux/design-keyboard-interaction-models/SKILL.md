---
name: design-keyboard-interaction-models
description: Define what every key does in a widget, page or application, including tab stops, arrow movement, focus return, shortcuts and conflicts with browsers, layouts and screen readers. Use when a custom grid, tree, toolbar or canvas cannot be used without a mouse, when Tab takes 60 presses, when shortcuts fire while typing or fail on foreign layouts. Not for route-change focus; see implement-focus-management-in-spas.
license: MIT
metadata:
  subcategory: accessibility
  technologies: aria, javascript, html
  stage: design
  level: senior
  environment: browser, desktop
  tools: browser devtools, screen reader
  outputs: key map, focus order specification, shortcut conflict table
  related: implement-focus-management-in-spas, build-accessible-modal-and-menu-components, design-high-density-professional-interfaces, test-with-screen-readers, design-desktop-application-interfaces
  version: '1.0'
  provenance: original
---

# Design keyboard interaction models

End state: a written key map covers every pointer action, each composite widget is one tab stop, and focus is always visible and somewhere sensible.

## Workflow

1. **List pointer actions**, including hover reveals, drag, right-click, double-click and wheel. Each needs a keyboard route (WCAG 2.1.1, A).
2. **Split the screen into tab stops.** Tab moves between widgets, arrows move inside one. A toolbar of 12 buttons is one stop; 12 unrelated form fields are 12.
3. **Adopt an existing pattern** from the ARIA Authoring Practices, and match the role to the keys. A role is a promise: `role="tree"` without arrow keys is worse than a plain list.
4. **Write the key map**:

   | Key | In a board or grid |
   |---|---|
   | Tab, Shift+Tab | Enter at the last-focused item; leave the widget |
   | Arrows | Neighbouring item; state whether edges wrap |
   | Home, End | First or last in the row or column |
   | Enter | Open or edit |
   | Space | Select, or pick up for moving |
   | Escape | Undo the innermost thing only: drag, edit, popup, selection |

5. **Choose the focus technique**: roving `tabindex` by default, since the browser scrolls and assistive technology follows. Use `aria-activedescendant` when real focus must stay in a text field, as in a combobox, and scroll the active option into view yourself.
6. **Specify focus after change**: deleted item to its next sibling, closed popup to its trigger, moved card stays focused in its new place.
7. **Provide a non-drag move**: pick up with Space, move with arrows, drop with Space, cancel with Escape, each step announced. A "Move to..." menu also satisfies WCAG 2.5.7, which concerns pointer users.
8. **Add shortcuts last**, with a `?` overview and hints in menus and tooltips.

## Decisions

- **Single-letter shortcuts** need a way to turn off, remap, or be active only on focus (WCAG 2.1.4, A). Speech-input users trigger them by talking.
- **`event.key`** for mnemonic shortcuts, since it follows the layout. **`event.code`** for positional ones such as WASD.
- **Selection follows focus** in tabs whose content is ready, and in single-select lists. Keep them separate if selecting triggers a request.

## Pitfalls

- **Ctrl+Alt equals AltGr on Windows.** A Ctrl+Alt+L shortcut prevents Polish users from typing "ł". Avoid the combination.
- **Shortcuts firing in inputs.** Ignore events from editable elements and while `event.isComposing` is true.
- **Overriding browser keys** such as Ctrl+F, Ctrl+L or Ctrl+T; some cannot be intercepted anyway. If you replace find, let a second press reach the browser.
- **`role="application"` on a large region** switches off screen reader reading keys for everything within.
- **Positive `tabindex` values** jump ahead of the whole page. Only 0 and -1 are useful.
- **Visual order changed by CSS** (`order`, `row-reverse`, grid placement) while Tab follows the DOM. Fix the source order.
- **Safari on macOS skips links on Tab** by default; test with the setting enabled before filing a bug.

## Verify

- Put the mouse away and complete the five main tasks. Note the key count, and shorten anything over 20 presses.
- Log each stop. In a loop press Tab, read `document.activeElement`, and test its box with `document.elementFromPoint` at the centre and corners. Zero hits means that it is covered, a WCAG 2.4.11 failure.
- Press Escape at every nesting depth; exactly one layer closes.
- Repeat shortcuts with German and French layouts active.
- With NVDA on, the widget's arrow keys still work and each move is spoken.

## References

- [ARIA APG: Developing a keyboard interface](https://www.w3.org/WAI/ARIA/apg/practices/keyboard-interface/)
- [WCAG 2.2: Character Key Shortcuts](https://www.w3.org/WAI/WCAG22/Understanding/character-key-shortcuts.html)
- [WCAG 2.2: Focus Not Obscured (Minimum)](https://www.w3.org/WAI/WCAG22/Understanding/focus-not-obscured-minimum.html)
