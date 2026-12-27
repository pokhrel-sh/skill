---
name: use-container-queries-for-components
description: Make components adapt to the space they are given instead of the viewport using size and style container queries and container units. Use when a card looks right in the main column but breaks in a sidebar, an @container rule never matches, an element collapses to zero width after adding container-type, or media queries multiply per placement.
license: MIT
metadata:
  subcategory: css
  technologies: css
  stage: implement
  level: mid
  environment: browser
  tools: chrome devtools, playwright
  outputs: container-aware components, placement test page
  related: build-layouts-with-grid-and-subgrid, implement-fluid-type-and-spacing, architect-css-with-cascade-layers, handle-browser-compatibility-and-polyfills
  version: '1.0'
  provenance: original
---

# Use container queries for components

End state: a component's layout depends only on its allotted width, so it works in a sidebar, modal or full-width column with no placement-specific CSS.

## Decisions

| Question | Tool |
|---|---|
| Page shell, navigation mode, print, pointer type | Media query |
| Component arrangement | Size container query |
| Variant chosen by a parent's token | Style query on a custom property |
| Smooth scaling with component width | `cqi` units in `clamp()` |

Size queries are widely available. Style queries on custom properties reached all current engines in May 2026, so keep a class fallback for older browsers. Scroll-state queries are Chromium only.

## Workflow

1. **Separate the container from what it styles.** An element cannot respond to a query on itself.

   ```css
   .card-slot { container: card / inline-size; }

   .card { display: grid; gap: 1rem; }
   @container card (inline-size > 28rem) {
     .card { grid-template-columns: 10rem minmax(0, 1fr); }
   }
   ```

2. **Name the container** whenever nesting is possible. An unnamed query binds to the nearest eligible ancestor, which can change when somebody wraps the component.
3. **Prefer `inline-size`.** `size` also contains height, so the box collapses to zero unless a height is set.
4. **Start from the narrow layout** and add with `>` conditions. Browsers without support, or components used outside a container, then get something sensible.
5. **Choose breakpoints from content**, where the line gets too long or the button wraps, not from device widths.
6. **For custom elements**, set `container-type` on `:host` and query from the shadow styles.

## Pitfalls

- **Inline-size containment removes the element's content from its own width.** In a flex row, a float, an inline-block or an `auto` grid column, a container shrinks to zero. Give it `flex: 1`, a width or a stretching track.
- **Custom properties cannot be used in the condition.** `@container (width > var(--bp))` never matches.
- **`rem` in the condition uses the root font size; `em` uses the container's**, so a large-text container switches later.
- **Container units without a container fall back to the small viewport**, which looks plausible until the component moves.
- **A container establishes a stacking context**, so a dropdown inside may slip beneath the next card. Render it with the popover API or raise the container.
- **Style queries need no `container-type`**; every element is a style container. The queried value must match its computed form, so register properties with `@property` before comparing lengths.
- **Resizing loops are prevented by containment**, but JavaScript that reads size and then changes the container's width can still oscillate.

## Verify

- Build one page placing the component in 240, 400 and 800 px slots at the same viewport width, and capture it in Playwright.
- In DevTools click the `container` badge and drag to resize; the layout switches at the stated value.
- Remove the wrapper: the component falls back to its narrow form rather than breaking.
- Open every menu and tooltip inside the container and look for clipping or overlap.

## References

- [CSS container queries](https://developer.mozilla.org/en-US/docs/Web/CSS/Guides/Containment/Container_queries)
- [container-type](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Properties/container-type)
- [CSS Conditional Rules Level 5](https://www.w3.org/TR/css-conditional-5/)
