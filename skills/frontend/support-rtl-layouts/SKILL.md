---
name: support-rtl-layouts
description: Make an interface work in Arabic, Hebrew, Persian and Urdu with logical CSS, correct bidirectional text, mirrored icons and adjusted gestures. Use when adding a right-to-left locale, phone numbers or punctuation appear scrambled, margins sit on the wrong side, sliders and carousels move backwards, or Arabic letters look disconnected.
license: MIT
metadata:
  subcategory: quality
  technologies: css, html, javascript
  stage: implement
  level: mid
  environment: browser
  tools: playwright, stylelint, chrome devtools
  outputs: logical css, bidi fixes, rtl screenshots
  related: internationalize-frontend-with-icu-messages, test-visual-regressions, build-layouts-with-grid-and-subgrid, handle-browser-compatibility-and-polyfills
  version: '1.0'
  provenance: original
---

# Support RTL layouts

End state: setting `dir="rtl"` on `<html>` mirrors the layout with no parallel stylesheet, and mixed-direction text reads correctly wherever user content appears.

## Workflow

1. **Set `lang` and `dir` on `<html>`** from the server. Direction is a property of content, so use the attribute and not the CSS `direction` property.
2. **Convert physical CSS to logical**, directory by directory:

   | Physical | Logical |
   |---|---|
   | `margin-left`, `padding-right` | `margin-inline-start`, `padding-inline-end` |
   | `left: 0` | `inset-inline-start: 0` |
   | `text-align: left` | `text-align: start` |
   | `border-top-left-radius` | `border-start-start-radius` |
   | `float: right` | `float: inline-end` |

   Flex, grid and tables already follow direction. If a legacy sheet cannot be converted, generate the mirror with RTLCSS and plan its removal.
3. **Handle what has no logical form**: `transform: translateX()`, `background-position`, `box-shadow` offsets, gradients and `transform-origin`. Multiply by a variable:

   ```css
   :root { --dir: 1; }
   :root:dir(rtl) { --dir: -1; }
   .drawer[data-closed] { transform: translateX(calc(-100% * var(--dir))); }
   .icon-next:dir(rtl) { scale: -1 1; }
   ```

4. **Mirror only directional icons**: back, next, send, undo, list indent, progress. Do not mirror clocks, ticks, media playback, logos, or anything containing text or digits.
5. **Isolate foreign text.** Wrap names, codes and user content in `<bdi>`, and put `dir="auto"` on inputs, comments and message bubbles.
6. **Reverse interaction**: ArrowLeft goes to the next item in RTL tab lists and carousels, and swipe directions swap.

## Pitfalls

- **Phone numbers, file paths and card numbers reorder** within Arabic text: `+971 50 123 4567` may end with the plus sign. Isolate with `dir="ltr"`.
- **Trailing punctuation jumps** to the other side when an English sentence sits in an RTL paragraph. That is missing isolation, not a font bug.
- **`letter-spacing` breaks Arabic's joined letters.** Reset it to 0, and drop italics and all-caps styles.
- **`scrollLeft` is zero at the right edge and goes negative** in RTL. Carousels that compute from 0 upwards stop working; prefer `scrollIntoView`.
- **`getBoundingClientRect` and pointer coordinates remain physical**, so popover and drag code needs explicit handling.
- **Arabic script needs more vertical room.** Line heights tuned to Latin clip dots and vowel marks; check fonts of the same pixel size, as Arabic often appears smaller.
- **Charts and timelines**: follow local convention rather than assuming; numeric axes commonly stay left to right.
- **Digits**: Arabic locales differ in using Western or Arabic-Indic numerals. Let `Intl` decide by region.

## Verify

- Toggle `document.documentElement.dir = 'rtl'` on every template and look for leftovers hugging the wrong side.
- Capture LTR and RTL screenshots in Playwright, with real Arabic strings rather than mirrored English.
- Enter "שלום (test) 123" and an English comment in the same thread; order, brackets and alignment are right.
- Operate tabs, slider, carousel, drawer and date picker with arrow keys and swipes.
- Lint for physical properties so new ones fail review. Have a native reader check final screens.

## References

- [W3C: structural markup and right-to-left text](https://www.w3.org/International/questions/qa-html-dir)
- [CSS logical properties and values](https://developer.mozilla.org/en-US/docs/Web/CSS/Guides/Logical_properties_and_values)
- [`<bdi>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/bdi)
- [Material: bidirectionality](https://m2.material.io/design/usability/bidirectionality.html)
