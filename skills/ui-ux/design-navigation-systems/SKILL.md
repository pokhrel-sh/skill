---
name: design-navigation-systems
description: Choose and specify the navigation controls for an app or site, covering top bar, sidebar, tabs, breadcrumbs, mobile patterns, current-location cues and overflow. Use when nav items no longer fit, when people get lost or press back to escape, when a hamburger hides primary sections on desktop, or when mobile and desktop menus disagree. Not for deciding what the categories are; see design-information-architecture.
license: MIT
metadata:
  subcategory: structure
  technologies: html, any
  stage: design
  level: mid
  environment: browser, mobile
  tools: browser devtools
  outputs: navigation specification, responsive behaviour table, keyboard behaviour notes
  related: design-information-architecture, design-search-and-filter-experiences, design-keyboard-interaction-models, implement-focus-management-in-spas, design-responsive-layouts
  version: '1.0'
  provenance: original
---

# Design navigation systems

End state: from any screen a person can tell where they are, what else exists and how to get back, by sight, by keyboard and at 320 px wide.

## Decisions

| Situation | Use | Limit to watch |
|---|---|---|
| Up to about 7 stable sections, wide content | Top bar | Longest translation fits at 1024 px without wrapping |
| Many sections, frequent switching, tool-like app | Left sidebar, 220-280 px, collapsible | Two levels; a third belongs in the page |
| Marketing or retail site, many equal categories | Mega menu | Everything visible at once, grouped with headings |
| 3-5 top destinations on a phone | Bottom tab bar | Destinations only, never actions such as "Create" mixed in without distinction |
| More than 5 on a phone | 4 tabs plus "More", or a drawer | Hidden items get used less, so never hide the revenue path |
| Sibling views of one object | Tabs | Same object, and content is not needed side by side |
| Depth of 3 or more | Breadcrumbs, plus the above | Shows hierarchy, not history |

## Workflow

1. **Rank destinations by frequency times importance** from analytics. The primary nav holds what most people use weekly; account, help and settings go into a utility area.
2. **Separate three layers**: global (same everywhere), local (within a section), contextual (links in content). Each needs a distinct place and look.
3. **Specify the current state with two cues**, such as weight plus a bar, because colour alone fails WCAG 1.4.1. Mark it `aria-current="page"`. A child page also highlights its parent section.
4. **Define overflow before it happens**: which items collapse first, in what order, at what container width.
5. **Open menus on click.** If hover is also required, add an open delay near 100-200 ms and tolerate diagonal travel, and keep the panel open while the pointer is over it (WCAG 1.4.13).
6. **Use the disclosure pattern for site menus**: a `button` with `aria-expanded` and a list of links. `role="menu"` is for application commands and obliges you to implement arrow keys, Home, End and type-ahead.
7. **Fix the order across pages.** WCAG 3.2.3 (AA) requires repeated navigation in the same relative order, and 3.2.6 (A) requires the same of help links.
8. **Preserve state on return**: scroll position, filters and selected tab survive back.

## Pitfalls

- **A parent label that both navigates and opens a submenu.** Touch and keyboard users can do only one. Split it into a link and a button, or make the parent a plain opener with an "Overview" item inside.
- **Sticky headers hide the focused element** when tabbing backwards or jumping to anchors. Set `scroll-padding-top` to the header height; entirely covered focus fails 2.4.11 (AA).
- **An icon-only collapsed sidebar** turns navigation into a memory test. Keep labels through tooltips on focus as well as hover, and remember the user's choice.
- **Closed drawers that are only moved off-screen** remain in the tab order. Use `inert`, `hidden` or `visibility: hidden`.
- **Client-side tabs without URLs** cannot be linked and lose their place on refresh.
- **Badge counts everywhere** stop meaning anything. Show them only if the person can clear them.

## Verify

- Trunk test: open five deep pages from a shared link. A newcomer can name the product, the section, the page and its siblings on each.
- With the mouse unplugged, open, traverse and leave every menu. Escape closes it and focus returns to its trigger.
- Load at 1280 px and zoom to 400%. Every destination stays reachable without sideways scrolling.
- Substitute German or pseudo-localised labels and check that nothing truncates.
- Compare menu item order across page templates with a script, not by eye.

## References

- [ARIA APG: Disclosure navigation menu example](https://www.w3.org/WAI/ARIA/apg/patterns/disclosure/examples/disclosure-navigation/)
- [NN/g: Hamburger menus and hidden navigation](https://www.nngroup.com/articles/hamburger-menus/)
- [WCAG 2.2: Consistent Navigation](https://www.w3.org/WAI/WCAG22/Understanding/consistent-navigation.html)
