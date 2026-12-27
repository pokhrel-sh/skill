---
name: design-data-tables
description: Specify columns, alignment, sorting, selection, bulk actions, overflow and small-screen behaviour for tables people compare and act on. Use when rows are hard to follow, numbers cannot be compared, the table scrolls sideways and loses its row labels, "select all" picks an unexpected set, or a table is squashed on phones. Not for rendering thousands of rows; see virtualize-long-lists-and-tables.
license: MIT
metadata:
  subcategory: components
  technologies: html, css
  stage: design
  level: mid
  environment: browser
  tools: browser devtools
  outputs: column specification, interaction rules, responsive plan
  related: virtualize-long-lists-and-tables, design-search-and-filter-experiences, design-high-density-professional-interfaces, design-destructive-action-safeguards, design-dashboards-for-decisions
  version: '1.0'
  provenance: original
---

# Design data tables

End state: a person can find a record, compare values down a column, and act on a set while knowing exactly which rows are included.

## Workflow

1. **Name the main task**: find one, compare many, or act on several. It sets the defaults for sort, density and which columns appear.
2. **Specify each column**:

   | Property | Rule |
   |---|---|
   | Order | Identifier first, then what decisions use, then metadata |
   | Alignment | Text at start; quantities at end; headers align with their data; identifiers and dates at start |
   | Format | One precision per column, unit in the header, tabular figures |
   | Width | Minimum from real 95th-percentile content, and which column absorbs slack |
   | Empty value | A dash with an accessible label if "none"; distinct from zero and from "not loaded" |

3. **Cut the default to what fits**, commonly six to eight columns. The rest go in a column picker, remembered per user, or in a detail panel.
4. **Freeze the header and the identifier column.** Show a shadow at the edge only while something is hidden beneath.
5. **Make the row tall enough for its use**: around 32-36 px compact, 44-52 default. Row actions still need 24 by 24 CSS px targets or equivalent spacing (WCAG 2.5.8 AA).
6. **Define sorting**: the first click gives the most useful direction (descending for amounts and dates, ascending for names), always with a unique tiebreaker. Mark with `aria-sort` on the one active header, whose label is a `button`.
7. **Define selection scope in words.** The header checkbox selects this page, then a banner offers "All 50 on this page selected. Select all 1,284 matching." State what happens to selection after filtering.
8. **Plan narrow screens per task**: comparing means horizontal scroll with a frozen column; finding means a list of two-line rows. Turning every cell into a stacked label and value destroys comparison.

## Decisions

- **Lines, stripes or neither**: hairlines suit most. Stripes help very wide rows with few interactive states, but they conflict with hover, selected and error tints.
- **Pagination** if users say "page 3" or act on sets; **infinite scroll** almost never in tables, because the footer, totals and position are lost.
- **Native `table`** for reading and simple controls. `role="grid"` only for spreadsheet-like editing, as it commits you to arrow-key movement between cells.
- **Row click to open** must have a real link in the identifier cell as well, for new tabs and keyboards.

## Pitfalls

- **`display: block` or `flex` on table elements** strips table semantics in some browsers. Restore the roles, or wrap the table instead of altering it.
- **`overflow` on a wrapper breaks sticky headers** relative to the page, because the wrapper becomes the scroll container. Give it a height.
- **A scrollable wrapper without focusable content** cannot be scrolled by keyboard in every browser. Add `tabindex="0"`, a role and a name.
- **Sorting only the loaded page** gives a false maximum. Sort on the server when data is paged.
- **Truncating the middle of what differs**: "invoice-2026-…" in every row. Truncate identifiers in the middle, or widen.
- **Live updates reorder rows under the pointer.** Hold the order until the user asks for a refresh.

## Verify

- Ask someone for the largest value in a column and for its row's name; no finger-tracing is needed.
- Load the longest names, negative amounts and 0, 1 and 10,000 rows.
- Select across pages, filter, then run a bulk action on test data: affected count equals the count that was shown.
- With a screen reader's table commands, moving down a column announces the row header, and sort changes are announced.
- At 320 CSS px only the table region scrolls sideways, not the page.

## References

- [NN/g: Data tables, four major user tasks](https://www.nngroup.com/articles/data-tables/)
- [ARIA APG: Sortable table example](https://www.w3.org/WAI/ARIA/apg/patterns/table/examples/sortable-table/)
- [WCAG 2.2: Reflow](https://www.w3.org/WAI/WCAG22/Understanding/reflow.html)
