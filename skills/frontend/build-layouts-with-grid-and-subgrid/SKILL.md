---
name: build-layouts-with-grid-and-subgrid
description: Build page and card layouts with CSS Grid, subgrid and flexbox that survive long content, narrow screens and reordering. Use when card titles and buttons do not line up across a row, a 1fr column overflows because of a table or long URL, auto-fit cards stretch or spill on phones, or flexbox hacks imitate a grid.
license: MIT
metadata:
  subcategory: css
  technologies: css, html
  stage: implement
  level: junior
  environment: browser
  tools: chrome devtools grid inspector, firefox devtools
  outputs: layout css, content stress page
  related: use-container-queries-for-components, debug-css-stacking-and-overflow, support-rtl-layouts, implement-fluid-type-and-spacing
  version: '1.0'
  provenance: original
---

# Build layouts with grid and subgrid

End state: the container defines the tracks, items align through shared tracks rather than fixed heights, and nothing overflows with worst-case content.

## Decisions

- **Both axes matter, or items align across rows**: grid.
- **One row or column whose items size themselves**: flex.
- **Children of siblings must align with each other** (card heading, body, footer): subgrid.
- **Column count depends on space, not device**: `auto-fill`/`auto-fit` with `minmax`, no media query.
- **Uneven brick layouts**: `display: grid-lanes` ships only in recent Safari, so use multi-column or explicit spans and treat it as an enhancement.

## Workflow

1. **Card rows with aligned parts**: each card spans the shared rows and adopts them.

   ```css
   .cards {
     display: grid;
     grid-template-columns: repeat(auto-fill, minmax(min(100%, 18rem), 1fr));
     gap: 1.5rem;
   }
   .card {
     display: grid;
     grid-row: span 3;
     grid-template-rows: subgrid;
     gap: .5rem;
   }
   ```

   `span 3` must equal the number of direct children. A fourth child is forced into the last row and overlaps.
2. **Guard the minimum** with `min(100%, 18rem)`. A bare `minmax(18rem, 1fr)` overflows any container narrower than 18rem.
3. **Page shell**: named areas plus `minmax(0, 1fr)` for the main column.
4. **Full-bleed sections inside a centred column**: use named lines, `[full-start] minmax(1rem, 1fr) [content-start] minmax(0, 65rem) [content-end] minmax(1rem, 1fr) [full-end]`, and place children by name.
5. **Stress it** with an empty card, a 60-character unbroken word, a wide table and 200% zoom.

## Pitfalls

- **`1fr` means `minmax(auto, 1fr)`**, so a track never shrinks below its content's min-content width. A `<pre>`, table or long URL widens the page. Use `minmax(0, 1fr)`, or `min-width: 0` on the item.
- **`auto-fit` collapses empty tracks**, so two results in a five-column grid stretch to half the width each. `auto-fill` keeps card size.
- **Subgrid has no implicit tracks** in the subgridded axis, and its line numbers restart at 1.
- **`gap` on the subgrid may differ from the parent**; the browser centres the difference in the gutters, which looks like misalignment by a few pixels.
- **Percentages in `grid-template-rows`** resolve to auto when the container has no definite height.
- **`order`, explicit placement and `dense` packing change only what is seen.** Tab and reading order follow the DOM, so do not reorder interactive content visually.
- **Implicit rows** come from misplaced items; an unexpected blank band usually means a typo in a line name.

## Verify

- Turn on the grid overlay with line numbers and confirm every card's parts sit on the same row lines.
- Drag the viewport from 320 px to 1920 px continuously. `document.documentElement.scrollWidth === document.documentElement.clientWidth` holds throughout.
- Zoom text to 200% and Tab through: focus order matches what the eye reads.
- Switch `dir="rtl"` and check that columns mirror without edits.

## References

- [Subgrid](https://developer.mozilla.org/en-US/docs/Web/CSS/Guides/Grid_layout/Subgrid)
- [minmax()](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Values/minmax)
- [CSS Grid Layout Level 2](https://www.w3.org/TR/css-grid-2/)
