---
name: establish-visual-hierarchy
description: Make the most important thing on a screen the first thing seen, by ranking content and then spending size, weight, contrast, position and space on that ranking. Use when a page "feels flat" or "too busy", when every card, button or heading competes, when users miss the primary action, or when stakeholders ask to make something pop. Not for font scales or palettes; see build-typography-system and build-accessible-color-system.
license: MIT
metadata:
  subcategory: visual
  technologies: css, any
  stage: design
  level: mid
  environment: any
  tools: screenshot tool, image editor
  outputs: ranked content list, revised layout, before and after screenshots
  related: build-typography-system, build-accessible-color-system, define-spacing-and-layout-grid, polish-interface-details, audit-interfaces-from-screenshots
  version: '1.0'
  provenance: original
---

# Establish visual hierarchy

End state: at a glance, strangers name the same first, second and third thing on the screen, and that order equals the one you wrote down.

## Workflow

1. **Rank before styling.** List every element, then assign rank 1 (one item), rank 2 (two to four), rank 3 (the rest). If the team cannot agree on rank 1, the problem is product scope, and no styling repairs it.
2. **Capture the current screen and blur it** by about 1% of its width. Shapes that survive are what people notice first. Compare them with your ranks.
3. **Demote before promoting.** Take prominence away from rank 3: drop borders and card backgrounds, set metadata in the muted text colour, turn secondary buttons into plain ones. Removing competition usually beats enlarging the winner.
4. **Spend two levers per rank step, not five.** Levers are size, weight, contrast, saturation, isolation (space around it) and position. Start with a size ratio of at least 1.25 between adjacent ranks; smaller differences read as mistakes.
5. **Give rank 1 isolation.** Its distance to neighbours should be visibly larger than any gap inside groups.
6. **Limit filled primary buttons to one per view.** In repeated rows, use quiet buttons and let the row carry attention.
7. **Put the label under the value** in type weight: "Total" small and muted, "$1,240" large. The reverse is a common default and buries the data.
8. **Recheck with real content**, including the longest title and an empty image.

## Decisions

- **Size** for what is read, **contrast** for what is scanned, **saturated colour** for what is acted on, **position** for what is sequential.
- **A larger heading is wrong** when the heading only names the page the user already chose. In applications, page titles can be modest at 18-24 px, leaving the size to the data.
- **Marketing pages** can use ratios of 2.5 or more between the headline and body. Dense tools rarely exceed 1.5.

## Pitfalls

- **Pale grey as "secondary".** `#9ca3af` on white is 2.5:1 and fails the 4.5:1 that WCAG 1.4.3 sets for text. Lower the rank with size or weight first, then use a grey of at least 4.5:1.
- **Styling follows the heading level.** Choose `h1`-`h6` for the document outline and style by class. Skipping to `h4` for its look breaks heading navigation.
- **Cards within cards.** Every border adds an edge at the same strength as content. Try space alone, then a hairline, then a surface.
- **Warning colour used for decoration** leaves nothing for a real warning.
- **Dark mode reorders the page.** Images and white illustrations become the brightest objects. Repeat the blur check in both themes.
- **Everything above the fold** is a request to rank nothing. Show that something continues, and trust scrolling.

## Verify

- Five-second test: show the screenshot to five people for five seconds, then ask what the page is for and what they would click. At least four agree with rank 1.
- Convert the capture to greyscale. Order survives without hue.
- Look at the image at 25% scale; rank 1 is still identifiable.
- Count elements that use the accent colour or the heaviest weight. More than about five in one viewport means the levers are overspent.
- At 375 px wide, the source order still presents rank 1 first.

## References

- [WCAG 2.2: Contrast (Minimum)](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html)
- [Apple HIG: Typography](https://developer.apple.com/design/human-interface-guidelines/typography)
