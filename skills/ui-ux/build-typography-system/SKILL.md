---
name: build-typography-system
description: Define typefaces, a named type scale, line height, line length and numeral settings that hold up across languages, zoom and dense data. Use when a codebase has a dozen font sizes, when text looks cramped or lines run too long, when numbers jitter as they update, when the font swap shifts layout, or when accents and CJK text clip. Not for writing clamp() formulas; see implement-fluid-type-and-spacing.
license: MIT
metadata:
  subcategory: visual
  technologies: css, web fonts
  stage: design
  level: mid
  environment: browser
  tools: browser devtools
  outputs: type scale, font stack with fallback metrics, usage rules, specimen page
  related: implement-fluid-type-and-spacing, optimize-web-images-and-fonts, establish-visual-hierarchy, build-design-token-pipeline, support-rtl-layouts
  version: '1.0'
  provenance: original
---

# Build a typography system

End state: six to eight named styles cover the product, each fixing size, line height, weight and tracking together, shown on a specimen page with hostile strings.

## Discover

Count what exists before designing. This tallies rendered text by size and weight on a page:

```js
const tally = {};
for (const el of document.querySelectorAll('body *')) {
  if (![...el.childNodes].some(n => n.nodeType === 3 && n.data.trim())) continue;
  const s = getComputedStyle(el);
  const key = `${s.fontSize} / ${s.lineHeight} / ${s.fontWeight}`;
  tally[key] = (tally[key] ?? 0) + 1;
}
console.table(tally);
```

Check the languages shipped, too, since they set the font and line-height floor.

## Workflow

1. **Choose the body size first**: 16 px for reading, 14 px for dense tools, 12 px as the floor for labels. Express in `rem` so that the browser's font-size preference works.
2. **Derive the scale from use, then round.** A ratio of 1.2 suits applications, 1.25-1.333 editorial pages. From 14: 12, 14, 16, 20, 24, 30. Drop any step that no screen needs.
3. **Name by role** (`body`, `label`, `title`, `display`), bundling size, line height, weight and letter spacing. Exposing them separately is how seventeen variants arose.
4. **Set line height inversely to size**: about 1.5 for body, 1.3-1.4 for dense UI, 1.1-1.2 for display. Keep it unitless.
5. **Cap the measure.** `65ch` is not 65 characters: `ch` is the width of "0", which is wider than an average letter, so a sans face such as Arial fits around 80 characters in it. Use `52ch` to `60ch` for a true 65-75.
6. **Set numerals**: `font-variant-numeric: tabular-nums` for tables, timers and prices that update. Confirm that the font has the `tnum` feature, because without it the declaration does nothing.
7. **Give the fallback matching metrics** with `size-adjust`, `ascent-override` and `descent-override` in an `@font-face` that points at a local font, so the swap does not move text.
8. **Balance headings** with `text-wrap: balance`; browsers apply it only to short blocks, so it is harmless elsewhere but useless for paragraphs.

## Decisions

- **System fonts** for tools where speed and native feel matter. **One variable family** when weights vary. A second family must have a job, such as code or display.
- **Two weights for UI**, regular and semibold. Medium next to regular at 13 px is invisible on low-density screens.
- **Letter spacing**: slightly negative above 32 px, zero for body, positive only for short all-caps labels.

## Pitfalls

- **Missing weights are faked.** Without a 600 file the browser smears 400. Use `font-synthesis: none` during development to expose it.
- **Subsetting to Latin** drops Polish, Vietnamese or the ₹ sign into another font mid-word.
- **`overflow: hidden` with line height 1** cuts descenders and stacked Vietnamese diacritics.
- **Fixed heights break under user spacing.** WCAG 1.4.12 (AA) demands no loss at line height 1.5, letter spacing 0.12em, word spacing 0.16em and paragraph spacing 2em.
- **Italic in CJK** is slanted artificially and hard to read. Use weight or emphasis marks.

## Verify

- Rerun the tally: only named styles appear.
- Specimen strings render without clipping: `Il1O0`, `Ấệ gjpqy`, `Größenänderungsschaltfläche`, a 14-digit number, an Arabic line.
- Inject the 1.4.12 values with a stylesheet, then list elements whose `scrollHeight` exceeds `clientHeight` while overflow is hidden. None carry text.
- DevTools "Rendered fonts" shows one expected family per element in every shipped language.

## References

- [WCAG 2.2: Text Spacing](https://www.w3.org/WAI/WCAG22/Understanding/text-spacing.html)
- [MDN: font-variant-numeric](https://developer.mozilla.org/en-US/docs/Web/CSS/font-variant-numeric)
- [MDN: CSS length units, including ch](https://developer.mozilla.org/en-US/docs/Web/CSS/length)
