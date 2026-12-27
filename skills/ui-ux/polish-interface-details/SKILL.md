---
name: polish-interface-details
description: Run a finishing pass on a working interface covering control states, alignment, nested radii, truncation, focus rings, pluralisation, image loading and dark theme, each checked in rendered output. Use when a feature works but "feels off" or unfinished, before a launch or demo, or when a designer returns a list of tiny visual bugs. Not for rethinking layout or direction; see establish-visual-hierarchy.
license: MIT
metadata:
  subcategory: visual
  technologies: css, html
  stage: implement
  level: junior
  environment: browser
  tools: browser devtools, headless browser
  outputs: defect list with captures, fixes, state gallery
  related: establish-visual-hierarchy, define-spacing-and-layout-grid, design-purposeful-motion, audit-interfaces-from-screenshots, test-visual-regressions
  version: '1.0'
  provenance: original
---

# Polish interface details

End state: every control has been seen in every state, with hostile content, in both themes, and the remaining roughness is listed rather than undiscovered.

## Workflow

1. **Build a state gallery first**: one page rendering each component in default, hover, focus-visible, active, disabled, loading, error, selected and selected-plus-hover. Bugs live in the combinations, and one capture then covers them all.
2. **Feed hostile content**: a 60-character name, one character, zero, 1,000,000, a missing image, a word with no spaces, text with emoji, a right-to-left name in a left-to-right row.
3. **Capture at device scale factors 1 and 2** and inspect at 200-400% enlargement. Half-pixel borders and blurry icons are invisible on a Retina laptop and obvious on an office monitor.
4. **Go through the list below** in order; earlier items cause later ones.
5. **Fix at the token or component**, never on the page. A page-level nudge returns with the next feature.

## Checklist with measurable targets

- **Radius**: inner radius equals outer radius minus the padding between them. Outer 16 with 8 padding gives inner 8. Identical values make corners look pinched.
- **Borders**: controls in one row have the same rendered height, input, select and button alike. Compare `getBoundingClientRect().height`.
- **Icon and text**: `align-items: center` centres the line box, and fonts with uneven ascent then look 1 px low. Correct in the component.
- **Focus ring**: `:focus-visible` outline of 2 px or more with 2 px offset, at least 3:1 against what surrounds it, not clipped by `overflow: hidden` parents.
- **Hover**: guarded by `@media (hover: hover)`, so it does not stick after a tap. It must not change size or weight, which moves neighbours. Reserve bold width with a hidden duplicate if needed.
- **Pressed**: visible within 100 ms, even if the result takes longer.
- **Truncation**: single-line ellipsis needs `min-width: 0` on the flex child. The full value is reachable by keyboard, not merely through a `title` attribute.
- **Text**: "1 items", "0 result(s)", doubled full stops, straight quotes in headings, mixed title and sentence case.
- **Numbers**: tabular figures where values change; a real minus sign or consistent hyphen; units separated from values.
- **Images**: dimensions reserved, a background colour while loading, `object-fit` set, and an inset hairline on white product photos over white surfaces.
- **Scroll**: panels end in a partly visible row rather than a clean cut that hides the remainder. `overscroll-behavior: contain` in drawers.
- **Dark theme**: shadows replaced with lighter surfaces, logo variant present, no white flash in embedded frames.
- **Selection and autofill**: `::selection` legible; browsers paint autofilled inputs with their own background, so check contrast there.

## Pitfalls

- **Polishing by adding.** Extra shadows and transitions hide defects for a week. Most fixes here remove or align something.
- **`transition: all`** animates layout properties, height on open and colours on theme change. List the properties.
- **`outline: none` left over** from an earlier hover experiment. Search for it.
- **`cursor: pointer` on text** that does nothing, or its absence on rows that navigate.
- **Zoomed captures of scaled displays** mislead. Set the scale factor explicitly rather than using a screenshot from your own monitor.

## Verify

- Compare the state gallery before and after; differences are only the intended ones.
- Tab through each screen: the ring is complete on all four sides everywhere.
- Set the browser to 110%, 125% and 150%. Borders stay even and nothing overlaps.
- Someone unfamiliar with the feature looks for flaws for five minutes and finds none that are missing from the open list.

## References

- [WCAG 2.2: Focus Visible](https://www.w3.org/WAI/WCAG22/Understanding/focus-visible.html)
- [Playwright: Emulation, including device scale factor](https://playwright.dev/docs/emulation)
