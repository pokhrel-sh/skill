---
name: avoid-generic-ai-interface-aesthetics
description: Replace the default look of generated interfaces (indigo gradients, uniform rounded cards, emoji icons, centred hero with pill badge, invented statistics) with decisions derived from the product, its content and its users. Use when asked to make a UI "not look AI-generated", when output resembles every other template, or before producing a landing page or app screen from a loose prompt. Not for small finish defects; see polish-interface-details.
license: MIT
metadata:
  subcategory: visual
  technologies: css, html, tailwind
  stage: design
  level: mid
  environment: browser
  tools: headless browser, browser devtools
  outputs: design direction note, style census, revised screens with captures
  related: polish-interface-details, establish-visual-hierarchy, build-typography-system, build-accessible-color-system, audit-interfaces-from-screenshots
  version: '1.0'
  provenance: original
---

# Avoid generic AI interface aesthetics

End state: each visible choice traces to a fact about the product, and hiding the logo would not let the page pass for a competitor's.

The generic look is what remains when no constraint was supplied. The remedy is to supply constraints before styling, then to check the result for reversion to defaults.

## Discover

- Existing brand material wins: logo colour, printed matter, packaging, current product, tone of emails.
- Collect ten pieces of real content: actual names, amounts, photos, error texts. Real content has uneven lengths, which breaks template symmetry by itself.
- Ask who uses it, where, and next to which other software. A dispatcher at night and a wedding client need different density, contrast and tone.

## Workflow

1. **Write a direction note of five lines** before any CSS: one sentence of character with a trade-off ("precise over friendly"), typeface and why, colour source, density, and one distinctive device taken from the domain, such as ledger rules, map contours or timetable columns.
2. **Name three references from outside software** and say what is taken from each. "Clean and modern" is not a direction.
3. **Choose layout from the content's shape.** Three equal cards mean three equal things. If one matters most, give it the room; if items are compared, use a table; if sequential, a list.
4. **Build the hardest real screen first**, not the hero. Its decisions scale down; a hero's do not scale up.
5. **Limit ornament to one idea.** Then remove each effect in turn (gradient, shadow, blur, badge, animation), capture, and restore it only if something specific got worse.
6. **Take a census of the rendered page** and compare it with the thresholds below.

## Signals to check

| Signal | Threshold for concern | Replace with |
|---|---|---|
| One border radius on everything | A single large value on over 80% of boxes | Radius by size and role; nested radius = outer minus padding |
| Shadow on static containers | More than one elevation at rest | Space or a hairline; shadows only for things that float |
| Accent in the 250-290 hue range without a brand reason | Any | Colour from the brand or domain |
| Gradient text or background blobs | Any without purpose | Solid colour, photograph, product capture |
| Icon in a tinted square above each heading | Three or more | Drop the icons, or show the thing itself |
| All sections centred, same height | Three in a row | Left-aligned text, varied rhythm |
| Copy that fits any company | "Seamless", "Elevate", "Supercharge" | The verb and object of the product |

## Pitfalls

- **The default indigo also fails contrast**: `#6366f1` with white text is 4.47:1, just under the 4.5:1 of WCAG 1.4.3.
- **Invented proof.** Fake testimonials, customer logos, "10,000+ teams" and uptime figures are false claims. Leave a marked gap and ask for the real ones.
- **Swapping one cliché for another.** Cream background with a serif headline and terracotta accent, or black with one neon colour and monospace labels, are the current second defaults.
- **Novelty in controls.** Be distinctive in type, colour, layout and imagery; leave inputs, menus and scrolling conventional.
- **Decorative motion on every scroll step** hides content from fast readers and from capture tools.
- **Restyling an established product** when asked for one screen. Follow its system.

## Verify

- Swap test: replace the name and logo with a competitor's. List what no longer fits. An empty list means the direction is not in the design yet.
- Every row of the signal table is under its threshold or has a written reason.
- Capture at 375 and 1440 px and look at both. Real long content must not wreck the composition.
- Every number, quote and logo on the page has a source.

## References

- [WCAG 2.2: Contrast (Minimum)](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html)
- [Apple HIG: Typography](https://developer.apple.com/design/human-interface-guidelines/typography)
