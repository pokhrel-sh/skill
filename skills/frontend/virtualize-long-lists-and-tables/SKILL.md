---
name: virtualize-long-lists-and-tables
description: Render only visible rows of long lists, tables and feeds while keeping scroll position, keyboard access, focus and screen reader semantics intact. Use when thousands of rows freeze scrolling or filtering, when a virtual list renders every row or none, rows jump while scrolling up, or Ctrl+F and focus break after virtualising.
license: MIT
metadata:
  subcategory: rendering
  technologies: tanstack-virtual, react, css
  stage: implement
  level: mid
  environment: browser
  tools: tanstack virtual, chrome devtools, screen reader
  outputs: virtualised list, accessibility attributes, scroll tests
  related: improve-interaction-to-next-paint, eliminate-unnecessary-react-renders, design-data-tables, implement-cursor-pagination, test-with-screen-readers
  version: '1.0'
  provenance: original
---

# Virtualize long lists and tables

End state: DOM size stays constant as data grows, scrolling holds frame rate on a mid-range device, and users of keyboards and assistive technology can still reach every row.

## Decisions

- **Under a few hundred simple rows**: do not virtualise. Fix the row's own render cost.
- **Hundreds to a couple of thousand, mostly text**: try CSS first. `content-visibility: auto` with `contain-intrinsic-size: auto 48px` on each row keeps native find, selection, anchors and accessibility.
- **Thousands of rows or heavy cells**: virtualise.
- **Nobody reads past the first pages**: paginate, search or filter instead. This is often the right product answer.

## Workflow

1. **Give the scroll element a bounded height** and `overflow: auto`. If the parent grows with its content, every row counts as visible and all are rendered.
2. **Set up the virtualiser** with stable keys and a realistic estimate:

   ```tsx
   const v = useVirtualizer({
     count: rows.length,
     getScrollElement: () => ref.current,
     estimateSize: () => 48,
     getItemKey: i => rows[i].id,
     overscan: 8,
   });
   ```

3. **Position rows** inside a spacer of `v.getTotalSize()` with `transform: translateY(item.start)`. For variable heights attach `ref={v.measureElement}` and `data-index={item.index}`, and err towards the larger estimate so the content shrinks rather than pushes.
4. **Keep the focused row mounted.** Extend `rangeExtractor` to always include its index; otherwise scrolling unmounts it and focus falls to `<body>`.
5. **State the true size to assistive technology**: `aria-rowcount` on the table and `aria-rowindex` on each row, or `aria-setsize` and `aria-posinset` for lists.
6. **Provide replacements for what was lost**: an in-app search in place of Ctrl+F, "copy all" and export, and a print view.
7. **Restore scroll** on Back by saving the offset and measurements, not only the offset.

## Pitfalls

- **Browsers cap element height**, at roughly 33.5 million px in Chrome and 17.9 million px in Firefox. A million 40 px rows exceeds both, and the tail becomes unreachable. Scale the scrollbar or page the data.
- **Margins on rows are not measured.** Use padding or the `gap` option.
- **Index keys** make measured heights stick to the wrong rows after a sort or prepend.
- **Images without dimensions** resize rows after measuring, which causes jumps when scrolling upward.
- **`display: grid` on `<table>` parts strips table semantics** in some browsers. Restore explicit `role` attributes.
- **jsdom reports zero sizes**, so component tests render no rows. Mock `initialRect` or test in a real browser.
- **React 19 may log a `flushSync` lifecycle warning** while scrolling; `useFlushSync: false` removes it at some cost in sync accuracy.

## Verify

- `document.querySelectorAll('[data-index]').length` stays near the visible count at top, middle and end.
- Record a fast fling at 4x CPU throttling: no blank bands longer than a frame or two, and no long tasks per scroll event.
- Focus a control in a row, scroll it away and back, then press Tab. Focus continues from the same place.
- Listen with a screen reader for "row 5,012 of 20,000".
- Resize the window, sort, and prepend items; the first visible row stays put.

## References

- [TanStack Virtual API](https://tanstack.com/virtual/latest/docs/api/virtualizer)
- [content-visibility](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Properties/content-visibility)
- [ARIA: grids and tables properties](https://www.w3.org/WAI/ARIA/apg/practices/grid-and-table-properties/)
