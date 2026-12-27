---
name: design-responsive-layouts
description: Plan how a screen changes from 320 px to ultra-wide, deciding what reflows, collapses, moves or disappears at content-driven breakpoints, and check it at zoom. Use when a page breaks between tablet and laptop, when mobile hides features people need, when 400% zoom causes two-way scrolling, or when only two mockup widths exist. Not for the CSS mechanics; see use-container-queries-for-components and build-layouts-with-grid-and-subgrid.
license: MIT
metadata:
  subcategory: contexts
  technologies: css, html
  stage: design
  level: mid
  environment: browser
  tools: headless browser, browser devtools
  outputs: layout behaviour table, breakpoint list, captures across widths
  related: use-container-queries-for-components, build-layouts-with-grid-and-subgrid, design-touch-interfaces, design-navigation-systems, define-spacing-and-layout-grid
  version: '1.0'
  provenance: original
---

# Design responsive layouts

End state: every region has a stated behaviour across the full width range, and nothing people need is missing at any size or zoom.

## Workflow

1. **List regions in priority order** as if there were one column. This is the source order, the small-screen order and the reading order.
2. **Assign each region one behaviour**:

   | Behaviour | Suits |
   |---|---|
   | Fluid | Text, cards; stops at a maximum |
   | Wrap | Sets of equal items; minimum width per item, not count per breakpoint |
   | Stack | Side-by-side pairs; say which goes first |
   | Collapse | Secondary navigation, filters; behind a labelled control |
   | Scroll within | Wide tables, code, timelines |
   | Swap | A different control for the same job, such as a table for a list |
   | Drop | Decoration only |

3. **Find breakpoints by dragging.** Widen from 320 until something looks wrong (a line over about 75 characters, a gap that separates related things), and put the breakpoint there. Two to four usually suffice.
4. **Let components respond to their container** and pages to the viewport. A card in a sidebar on a wide screen is a narrow card.
5. **Decide the wide end.** Above about 1440, cap and centre, add a column, or show more data. Stretching is a decision only for canvases and tables.
6. **Consider height.** Laptops often give 600-700 px of usable page height, and phones in landscape under 400. Sticky header plus sticky footer can consume half of that.
7. **Write the table into the ticket**, with captures at each breakpoint and just below it.

## Decisions

- **Same content everywhere.** Hiding a feature on phones requires evidence that nobody needs it there; people start and finish tasks on different devices.
- **`min-width` queries** for a mobile-first base. **`max-width`** only for isolating small-screen overrides, with range syntax to avoid overlap at the exact boundary.
- **Pointer and hover queries**, not width, decide target size and hover behaviour. Large tablets have fingers and small windows have mice.

## Pitfalls

- **Zoom is responsive design.** WCAG 1.4.10 (AA) requires no two-dimensional scrolling at 320 CSS px, which is a 1280 px window at 400%. Desktop users with low vision get your phone layout, with a mouse and keyboard.
- **`100vh` on phones** is measured with browser bars retracted, so the bottom button is cut off. Use `100dvh` or `100svh`.
- **`order` and `row-reverse` for rearranging** leave focus and reading order behind.
- **Media queries in `px` against text enlarged by user settings**: `em`-based ones adapt.
- **Grid children refuse to shrink** because their minimum size is their content. Set `min-width: 0` or `minmax(0, 1fr)`.
- **Fixed cookie bars and chat buttons** cover the primary action at 320 by 256.
- **Locked orientation** fails WCAG 1.3.4 (AA) unless essential.

## Verify

- Sweep widths and report the culprits for overflow:

  ```js
  for (let w = 320; w <= 1920; w += 40) {
    await page.setViewportSize({ width: w, height: 800 });
    const wide = await page.evaluate(() => {
      const max = document.documentElement.clientWidth;
      if (document.documentElement.scrollWidth <= max) return [];
      return [...document.querySelectorAll('body *')]
        .filter(e => e.getBoundingClientRect().right > max + 1)
        .map(e => e.tagName + '.' + e.className).slice(0, 5);
    });
    if (wide.length) console.log(w, wide);
  }
  ```

- Look at captures at 320, 375, 768, 1024, 1440, 2560 and 844 by 390. Overflow tests do not detect ugly.
- Set 400% zoom on a desktop browser and finish the main task.
- Raise the browser's default font to 24 px. Layout adapts without overlap.
- List the features reachable at 1440 and at 375. The lists are equal.

## References

- [WCAG 2.2: Reflow](https://www.w3.org/WAI/WCAG22/Understanding/reflow.html)
- [WCAG 2.2: Resize Text](https://www.w3.org/WAI/WCAG22/Understanding/resize-text.html)
- [Playwright: Emulation](https://playwright.dev/docs/emulation)
