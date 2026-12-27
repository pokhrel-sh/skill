---
name: implement-fluid-type-and-spacing
description: Build a type and spacing scale that interpolates between screen or container sizes with clamp() while still honouring browser zoom and user font settings. Use when headings jump at breakpoints, are huge on phones, stop growing when a user zooms, when computing clamp values from a design, or when iOS zooms into inputs.
license: MIT
metadata:
  subcategory: css
  technologies: css, design-tokens
  stage: implement
  level: mid
  environment: browser
  tools: chrome devtools, axe
  outputs: fluid tokens, zoom test results
  related: use-container-queries-for-components, build-design-token-pipeline, establish-visual-hierarchy, audit-wcag-2-2-conformance
  version: '1.0'
  provenance: original
---

# Implement fluid type and spacing

End state: a small set of tokens covers all sizes, each hits the designer's value at both ends, and text still reaches 200% under browser zoom.

## Workflow

1. **Collect four numbers per step**: size at the smallest supported width and size at the largest, plus those widths, for example 16 to 20 px between 360 and 1240 px.
2. **Compute the line in rem:**

   ```text
   slope     = (max - min) / (maxWidth - minWidth)
   intercept = min - slope * minWidth
   value     = clamp(min/16 rem, intercept/16 rem + slope*100 vi, max/16 rem)

   16 -> 20 between 360 and 1240:
   slope = 4/880 = 0.004545, intercept = 16 - 1.636 = 14.364
   clamp(1rem, 0.8977rem + 0.4545vi, 1.25rem)
   ```

3. **Keep every maximum at or below 2.5 times its minimum.** With a rem intercept, text can then reach 200% at 500% browser zoom, which WCAG 1.4.4 needs. Hero headings that exceed the ratio need a real zoom test.
4. **Publish tokens**, not formulas: `--step-0`, `--step-1`, `--space-m`. Components consume names only.
5. **Generate spacing from the same widths.** For large jumps, add pairs such as "small to large" that change faster than single steps.
6. **Inside components, use `cqi`** and widths based on the container, so a heading in a sidebar does not follow the window.
7. **Pair with line length and leading**: `max-width: 65ch` for prose and unitless `line-height` that falls as size grows.

## Decisions

- **Fluid** for headings, section spacing and hero areas.
- **Fixed rem** for body text in dense applications, tables, form controls and buttons, where consistency across panes matters more than smoothness.
- **Breakpoints** when the layout itself changes, since type should jump with it.

## Pitfalls

- **Bare `font-size: 4vw` does not respond to zoom.** Zooming shrinks the CSS viewport, cancelling the enlargement. The rem part is what grows.
- **`html { font-size: 62.5% }` breaks the arithmetic** above, along with third-party rem values. If present, divide by 10 and note it, or remove it.
- **A pixel root (`html { font-size: 16px }`) ignores the user's browser font setting.** Leave the root unset.
- **Inputs under 16 px make iOS Safari zoom on focus.** Clamp control text at a 1rem floor; do not disable zooming with `maximum-scale`.
- **Mixing `vw` and `vi`** gives different answers in vertical writing modes; standardise on `vi`.
- **Ultra-wide screens**: the upper clamp protects size, but spacing given as raw `vw` elsewhere still runs away.
- **Fluid line-height units** multiply unexpectedly when inherited. Unitless values avoid it.

## Verify

- Read `getComputedStyle(el).fontSize` at both design widths. It matches the specification to within half a pixel.
- At 1280 px wide, zoom from 100% to 500% and measure rendered height; at least double the original is reachable, with no clipped or overlapping text.
- Set the browser's default font size to 24 px. Everything grows.
- Drag slowly from narrow to wide and look for headings that wrap to one orphan word at intermediate widths, then apply `text-wrap: balance`.

## References

- [clamp()](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Values/clamp)
- [WCAG 1.4.4 Resize Text](https://www.w3.org/WAI/WCAG22/Understanding/resize-text.html)
- [Adrian Roselli: responsive type and zoom](https://adrianroselli.com/2019/12/responsive-type-and-zoom.html)
