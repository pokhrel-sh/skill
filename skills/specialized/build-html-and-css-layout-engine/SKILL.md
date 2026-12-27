---
name: build-html-and-css-layout-engine
description: Implement block, inline, flex and grid layout for a browser, email or document renderer, or for a native UI toolkit, with caching and conformance tests. Use when percentage sizes resolve wrongly, nested flex containers take exponential time, text wraps one pixel off, or output must match browsers for a CSS subset. Not for writing page styles; see debug-css-stacking-and-overflow.
license: MIT
metadata:
  subcategory: browsers
  technologies: css, rust, c++, taffy, harfbuzz
  stage: implement
  level: staff
  environment: any
  tools: web-platform-tests, browser as reference
  outputs: layout module, supported-feature list, reference tests
  related: debug-css-stacking-and-overflow, build-layouts-with-grid-and-subgrid, embed-javascript-engines, render-text-with-sdf-fonts, choose-desktop-application-framework
  version: '1.0'
  provenance: original
---

# Build an HTML and CSS layout engine

End state: a declared CSS subset whose box positions match a reference browser within a rounding unit, in time roughly linear in the number of boxes.

## Discover

Check whether Taffy (block, flexbox and grid in Rust) or Yoga (flexbox in C++) already covers the need. Text is the larger job: line breaking, bidirectional ordering, shaping and font fallback. Use HarfBuzz and ICU, or their Rust counterparts, instead of writing them.

## Workflow

1. **Write down the subset** and what happens to unsupported properties. Silent partial support produces endless bug reports.
2. **Keep separate trees**: DOM, computed styles, boxes, and fragments. One element may create no box, several boxes (list marker, anonymous blocks) or many fragments (an inline split over lines and pages).
3. **Resolve styles in stages**: cascade, inheritance, computed value. Keep percentages and `auto` unresolved until layout supplies the containing block.
4. **Define one interface for all layout modes**: input constraints (available width and height, each definite, min-content or max-content), output size, baselines and margins. A flex item can then contain a grid without special cases.
5. **Implement in order**: block, inline text, intrinsic sizes, positioned boxes, flex, grid, floats, tables. Floats interact with everything; drop them if the subset permits.
6. **Follow the numbered algorithms** of the flexbox and grid specifications step by step, naming functions after the steps. "Simplified" versions fail in the freeze loop for flexible lengths.
7. **Cache by constraint.** Flex layout measures children several times, so nested containers multiply. Store the last few results per node, keyed by the constraints, and give the measuring pass its own key.
8. **Use fixed-point units**, as Chromium does with 1/64 pixel. Floating-point sums make text wrap differently after a parent is measured twice. Snap to device pixels when painting only, by rounding edges and not widths.

## Rules that surprise implementers

- `height: 50%` behaves as `auto` when the parent's height is not definite. Percentage vertical padding and margins refer to the containing block's **width**.
- Flex items have `min-width: auto`, so long words prevent shrinking. Skipping this rule is the most common mismatch.
- Vertical margins collapse between siblings and through empty blocks and first children, but not across a new formatting context such as `overflow: hidden` or flex.
- Absolute positioning uses the padding box of the nearest positioned ancestor, and needs the static position from normal flow if offsets are `auto`.
- `line-height` space is split half above and half below the glyphs, and each line contains an invisible strut from the parent's font.
- Trailing spaces hang at line ends and do not affect wrapping.

## Pitfalls

- Recursion on hostile or generated documents overflows the stack. Limit depth or keep an explicit stack.
- `inf` or NaN from dividing by a zero flex sum spreads through all ancestors. Assert finite sizes at each boundary.
- Invalidation: a text change affects ancestors with intrinsic sizing and all later siblings. Begin with a complete relayout and add incremental work after measurement.
- Matching user-agent default styles matters as much as the algorithm. Body margins alone cause many "bugs".

## Verify

- Import the relevant `css-flexbox` and `css-grid` cases from web-platform-tests and track the pass rate in CI.
- Generate random small trees, lay them out in a browser and in your engine, and compare rectangles. Shrink failures automatically.
- Time nested flex containers at depth 5, 10 and 20; growth is linear.
- Lay out twice, and once from a warm cache. Results are bit-identical.

## References

- [CSS Flexible Box Layout](https://www.w3.org/TR/css-flexbox-1/)
- [CSS Grid Layout](https://www.w3.org/TR/css-grid-1/)
- [CSS 2 visual formatting model details](https://www.w3.org/TR/CSS2/visudet.html)
- [web-platform-tests reference tests](https://web-platform-tests.org/writing-tests/reftests.html)
