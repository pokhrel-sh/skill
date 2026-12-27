---
name: build-accessible-color-system
description: Build a palette with neutral, accent and status ramps mapped to roles that pass WCAG contrast in light and dark, and keep meaning without hue. Use when axe reports color-contrast, when brand colour fails as text or button, when greys are chosen per screen, when red and green are the only status cue, or when starting a palette. Not for wiring the theme switch; see implement-dark-mode-and-theming.
license: MIT
metadata:
  subcategory: visual
  technologies: css, oklch
  stage: design
  level: mid
  environment: any
  tools: python, browser devtools
  outputs: colour ramps, role mapping, contrast matrix for each theme
  related: implement-dark-mode-and-theming, build-design-token-pipeline, design-data-visualizations, avoid-generic-ai-interface-aesthetics, audit-wcag-2-2-conformance
  version: '1.0'
  provenance: original
---

# Build an accessible color system

End state: components reference roles, every permitted role pairing has a computed ratio in both themes, and a check fails the build if one drops below its threshold.

## Workflow

1. **List the jobs before the hues**: page, raised surface, text, muted text, border, control border, accent fill, text on accent, link, focus ring, and success, warning, danger and info as fill, text and subtle background.
2. **Build ramps in OKLCH** with fixed lightness steps shared by all hues, so step 600 of any hue has similar lightness. HSL cannot do this: at 50% lightness, yellow and blue differ enormously in luminance. Taper chroma at both ends to stay inside sRGB.
3. **Give neutrals a trace of the brand hue** (OKLCH chroma around 0.005-0.02).
4. **Assign roles by required contrast**, not by step number:

   | Pair | Minimum | Criterion |
   |---|---|---|
   | Text, including placeholder and muted | 4.5:1 | 1.4.3 AA |
   | Text at least 24 px, or 18.66 px bold | 3:1 | 1.4.3 AA |
   | Control boundary, icon, chart mark needed to understand | 3:1 against its neighbour | 1.4.11 AA |
   | Disabled controls, pure decoration, logos | none | exempt |

5. **Compute the matrix** with the bundled `scripts/contrast_matrix.py`. It composites translucent foregrounds, compares unrounded ratios and proposes the nearest passing lightness:

   ```bash
   python3 scripts/contrast_matrix.py --suggest \
     --fg text=#1b1d21 muted=#9ca3af link=#3b82f6 \
     --bg page=#ffffff raised=#f3f4f6
   python3 scripts/contrast_matrix.py --min 3 --fg control=#d1d5db --bg page=#ffffff
   ```

6. **Repeat for dark mode with its own mapping.** Lighten accents, lower their chroma, and check raised surfaces, which are lighter and therefore the worst case for text.
7. **Add a second cue for every status**: icon, word or shape.

## Decisions

- **Brand colour that fails**: keep it as a fill with dark text. `#eab308` manages 1.9:1 under white text and 10.9:1 under black. Use a darker step of the same hue for links.
- **One grey for both themes** does not exist in practice: `#767676` passes on white (4.54) and on pure black (4.62) but drops to 4.1 on a `#121212` surface. Map muted text separately per theme.
- **APCA** is useful as a second opinion on dark themes, but it is not part of WCAG 2.2 and cannot support a conformance claim.

## Pitfalls

- **Ratios must not be rounded.** `#777777` on white is 4.478 and fails; `#767676` is 4.54 and passes.
- **Passing on white, failing on the card.** `#6b7280` gives 4.83 on white but 4.39 on `#f3f4f6`. Test on the darkest light surface you allow.
- **Red and green with equal lightness** collapse for red-green colour blindness, which affects roughly one man in twelve. Separate them in lightness as well.
- **Hover and selected states** are untested in most audits, since tools see only the state on screen.
- **Text over gradients or photos** has no single ratio. Measure at the lightest pixel behind it, or add a solid scrim.
- **Links inside paragraphs marked only by colour** need 3:1 against surrounding text plus another cue on hover and focus. Underlining is simpler.

## Verify

- The matrix script exits 0 for all allowed pairs in each theme, in CI.
- Emulate deuteranopia and achromatopsia in DevTools (Rendering panel); statuses remain distinguishable.
- Turn on Windows forced colours or emulate `forced-colors: active`; borders and focus are still visible.
- Search the code for raw hex values outside the token files. The count is zero or only falls.

## References

- [WCAG 2.2: Contrast (Minimum)](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html)
- [WCAG 2.2: Non-text Contrast](https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast.html)
- [WCAG 2.2: Use of Color](https://www.w3.org/WAI/WCAG22/Understanding/use-of-color.html)
- [MDN: oklch()](https://developer.mozilla.org/en-US/docs/Web/CSS/color_value/oklch)
