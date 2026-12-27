---
name: define-spacing-and-layout-grid
description: Define a spacing scale, grouping rules, page grid, gutters and density settings so that layouts stop using arbitrary pixel values and related things look related. Use when margins are 13px here and 18px there, when labels float midway between two fields, when content touches the edges on phones, or when a review says the page looks unaligned. Not for writing the grid CSS; see build-layouts-with-grid-and-subgrid.
license: MIT
metadata:
  subcategory: visual
  technologies: css, design tokens
  stage: design
  level: mid
  environment: any
  tools: browser devtools
  outputs: spacing scale, grouping rules, page grid specification, density modes
  related: build-layouts-with-grid-and-subgrid, build-design-token-pipeline, establish-visual-hierarchy, design-responsive-layouts, polish-interface-details
  version: '1.0'
  provenance: original
---

# Define spacing and a layout grid

End state: under ten spacing values, a rule that says which to use between any two things, and a page grid whose columns, gutters and margins are stated for each width range.

## Workflow

1. **Collect the values in use.** Search the styles for `margin`, `padding` and `gap`, sort by frequency, and cluster. Most codebases already have a dominant base with noise around it, so adopt that base rather than importing a new one.
2. **Set the scale on a 4 px base with growing steps**: 4, 8, 12, 16, 24, 32, 48, 64, 96. Steps above 16 should grow by at least a third, because people cannot see the difference between 40 and 44.
3. **Write the grouping rule**: the gap between groups is at least twice the gap within a group. Label to its input 4-8, field to field 16-24, section to section 32-48.
4. **Give spacing to the parent.** Components have no outer margin; containers apply `gap`. This removes collapsing margins and first/last-child exceptions.
5. **Define the page grid** by range, with one content maximum:

   | Width | Columns | Gutter | Side margin |
   |---|---|---|---|
   | under 600 | 4 | 16 | 16 |
   | 600-1023 | 8 | 24 | 24 |
   | 1024 and up | 12 | 24 | 32, content capped at 1200-1440 |

6. **Choose alignment edges.** Aim for no more than three or four vertical lines on which content starts in one view. Hang icons and checkboxes into the margin so that text shares an edge.
7. **Define density as modes** (compact, default, comfortable) which change row padding and gaps while type size stays the same.

## Decisions

- **Columns for page regions, not for component internals.** Inside a card use the spacing scale; forcing 12 columns into 300 px produces 9 px gutters.
- **Full-width** for tables, canvases and maps. **Capped** for forms (about 480-640 px) and prose.
- **8 px base** instead of 4 if the product is marketing-led and has no dense tables.
- **Padding in `rem` or `px`**: with `rem`, spacing grows with the user's font preference and may crowd small screens. Use `rem` for vertical rhythm around text, `px` for hairlines and icon gaps.

## Pitfalls

- **Equal space on both sides of a heading** detaches it from its section. Put roughly twice as much above as below.
- **Line height adds invisible space.** 16 px text at 1.5 has about 4 px above and below, so a "16 px" gap measures nearer 24 to the eye. Compare screenshots, not declared numbers, or trim with `text-box` where supported.
- **`100vw` overflows** on systems with classic scrollbars, since it includes the scrollbar's width. Use `100%`.
- **Layout shifts when a scrollbar appears** between short and long pages. Reserve it with `scrollbar-gutter: stable`.
- **Optical against mathematical centring**: a play triangle or a chevron needs a nudge of 1-2 px. Document it at the component, or someone will "fix" it.
- **Overlapping negative margins** shrink clickable areas without any visual sign.

## Verify

- Computed `gap`, `margin` and `padding` values across the main pages belong to the scale; list exceptions with a reason.
- Draw an overlay of the columns on a capture and confirm region edges sit on it at 375, 768 and 1440.
- Remove all borders and backgrounds in DevTools. Groups are still recognisable from distance alone.
- With Windows or "always show" scrollbars there is no horizontal scroll.

## References

- [Microsoft: Spacing and sizes for Windows apps](https://learn.microsoft.com/en-us/windows/apps/design/style/spacing)
- [MDN: scrollbar-gutter](https://developer.mozilla.org/en-US/docs/Web/CSS/scrollbar-gutter)
