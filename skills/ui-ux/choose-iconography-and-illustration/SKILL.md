---
name: choose-iconography-and-illustration
description: Select one icon set, decide where icons need labels, and set rules for illustration, sizing, stroke and licensing so symbols are recognised and consistent. Use when icons come from three libraries, when testers guess an icon's meaning wrongly, when emoji stand in for icons, when icons look blurry or misaligned with text, or when illustration is being added to fill space. Not for alt text wording; see write-accessible-names-and-alt-text.
license: MIT
metadata:
  subcategory: visual
  technologies: svg, css
  stage: design
  level: mid
  environment: any
  tools: svg optimizer, browser devtools
  outputs: icon inventory, usage rules, illustration brief, licence record
  related: write-accessible-names-and-alt-text, polish-interface-details, avoid-generic-ai-interface-aesthetics, design-empty-states, build-accessible-color-system
  version: '1.0'
  provenance: original
---

# Choose iconography and illustration

End state: one set drawn on one grid, a visible label wherever the symbol is not universally known, and a recorded licence for every graphic.

## Discover

- Inventory icon imports and inline SVGs. For each, note its meaning, where it is used, its size and origin. Look for one symbol with two meanings and one meaning with two symbols. The first is worse.
- Check the bundle: importing a whole icon package or an icon font may ship thousands of unused glyphs.

## Workflow

1. **Decide whether the icon does work.** It earns a place if it speeds up scanning a repeated list, saves space for a known action, or shows a state. A distinct icon beside each heading in a feature grid does none of these.
2. **Pick a set on four criteria**: covers at least 90% of the inventory, has the sizes you need drawn natively, matches the type's weight, and allows your use.
3. **Match stroke to text.** At 16-20 px next to regular text, 1.5 px strokes sit well; next to semibold use 2 px. Draw missing icons on the same grid, corner radius and stroke ends.
4. **Render at native sizes** (16, 20, 24). A 24-unit icon with a 2 px stroke shown at 16 px has a stroke of 1.33 px and turns soft on standard-density screens. Use a set with a real 16 px variant.
5. **Use `currentColor`** so that icons follow text through hover, disabled, dark and forced-colours states.
6. **Label by familiarity.** Safe without visible text in context: search magnifier, close, plus, back arrow, play. Everything else gets a word, including "obvious" ones such as filter, share, archive and the heart.
7. **Test recognition**: show each unlabelled icon alone and ask "what would happen if you tapped this?" If fewer than about four in five answer correctly, add a label.
8. **Write an illustration brief** with purpose, palette, line weight, level of detail and what is never shown, plus three approved and three rejected examples.

## Decisions

- **Outline and filled** can express unselected and selected, if they are never also mixed for style.
- **Illustration** belongs in first-run, empty or success moments seen rarely. In screens used daily it becomes noise within a week.
- **Product screenshots or diagrams** are better than abstract scenes when the reader is deciding whether the product suits them.
- **SVG sprite or per-icon components** rather than icon fonts, which show boxes or wrong letters when the font fails and get read aloud by some screen readers.

## Pitfalls

- **Emoji as interface icons** render differently on each platform, ignore `color`, and are announced by name ("rocket").
- **Tooltips as the only label** do not exist on touch.
- **Direction**: arrows, "back", progress and lists mirror in right-to-left layouts; clocks, media play, logos and checkmarks do not.
- **Cultural and gestural symbols**, such as hands, animals, mailboxes and piggy banks, travel badly.
- **`viewBox` stripped by an optimiser** stops icons scaling. Check that it survives.
- **Licences vary inside one marketplace.** Some need attribution, or prohibit use in templates and logos. Record source, version and terms beside the asset.
- **Hairline icons in light grey** miss the 3:1 requirement of WCAG 1.4.11 when needed to understand the control.

## Verify

- Render every icon at each used size on one page at device scale factors of 1 and 2, then look for blur, clipped edges and uneven weight.
- Put icon and label in a row and zoom in: the icon's centre aligns with the x-height region of the text, not the line box.
- Hide all icons with CSS. Every task can still be completed.
- The inventory shows one origin per icon, one meaning per symbol.

## References

- [NN/g: Icon usability](https://www.nngroup.com/articles/icon-usability/)
- [WCAG 2.2: Non-text Contrast](https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast.html)
