---
name: write-accessible-names-and-alt-text
description: Write names for controls, regions, icons and form fields, and alternatives for images, charts and logos, choosing the right HTML mechanism for each. Use when axe reports button-name, link-name, image-alt or aria-prohibited-attr, when ten links say "Read more", when voice control cannot click a button, or when alt text is generated in bulk. Not for running the listening test; see test-with-screen-readers.
license: MIT
metadata:
  subcategory: accessibility
  technologies: html, aria, svg
  stage: implement
  level: junior
  environment: browser
  tools: browser devtools, axe-core
  outputs: name inventory, corrected markup, alt text guidelines
  related: test-with-screen-readers, audit-wcag-2-2-conformance, choose-iconography-and-illustration, design-data-visualizations, internationalize-frontend-with-icu-messages
  version: '1.0'
  provenance: original
---

# Write accessible names and alt text

End state: read out of context, every control's name says what it does or where it leads, and each image either carries its meaning in text or is silent.

## Workflow

1. **Get the inventory from the browser**, not the source. The Accessibility pane in DevTools shows the computed name and where it came from; `ariaSnapshot()` in Playwright lists a whole region.
2. **Choose the mechanism in this order**: visible text, `label` for fields, `aria-labelledby` pointing to text already on screen, visually hidden text, and `aria-label` last. Visible text is translated, selectable and seen by everyone.
3. **Write control names as verb plus object**, without the role: "Delete invoice 1042". The screen reader adds "button".
4. **Keep the visible words at the start of the name.** WCAG 2.5.3 (A) requires the name to contain the visible label. A button that shows "Send" but is named "Submit form" cannot be activated by saying "click Send".
5. **Make repeats distinct** by reference:

   ```html
   <h3 id="p7">Trail shoes</h3>
   <a id="r7" href="/p/7" aria-labelledby="r7 p7">Details</a>
   ```

6. **Decide on image alternatives by purpose**:

   | Image | Alternative |
   |---|---|
   | Decoration, or repeats adjacent text | `alt=""` |
   | Only content of a link or button | The destination or action, not the picture |
   | Informative photo | The point it makes here, usually under 125 characters |
   | Text in image | That text |
   | Chart or diagram | The conclusion in `alt`; data nearby in text or a table |
   | Logo linking home | "Acme home" |

7. **SVG**: decorative gets `aria-hidden="true"`; meaningful gets `role="img"` with `aria-label`.

## Pitfalls

- **`aria-label` on a plain `div` or `span`** is prohibited, since generic elements cannot be named, and support is unreliable. axe-core may only list it under `incomplete`, which most pipelines ignore. Add a real role or use text.
- **`aria-label` replaces the content** of a button or link, prices and counts within included.
- **A placeholder satisfies the checker** as a fallback name while still being a poor label. Look for `input` elements with a placeholder and no `label`.
- **A missing `alt` is different from an empty one.** Without the attribute, some screen readers read the file name.
- **`title` as the name** is unavailable to touch and keyboard users as a tooltip.
- **CSS-generated content joins the name.** An icon font glyph or "→" from `::before` may be spoken. Give it an empty alternative: `content: "→" / ""`.
- **State in the name.** "Mute" with `aria-pressed="true"` is right. Changing the label to "Unmute" while also setting pressed says the opposite.
- **Bulk-generated alt text describes pixels**: "a person holding a phone". It lacks the reason the image is there. Supply the surrounding paragraph as context, and have a person review anything informative.
- **"Image of..."** repeats the role. Mention the medium only if it matters ("Watercolour of...").

## Verify

- List all links and buttons by name alone. No duplicates lead to different places, and each makes sense without its surroundings.
- With macOS Voice Control or Windows Voice Access, say "click" plus the visible text for five controls. Each responds.
- Run axe with the rule `label-content-name-mismatch` named explicitly, because a default run omits it, and read `incomplete` results.
- Block images in the browser. The page still tells the same story.
- Switch the interface language; hidden labels change too.

## References

- [ARIA APG: Providing accessible names and descriptions](https://www.w3.org/WAI/ARIA/apg/practices/names-and-descriptions/)
- [WAI: An alt decision tree](https://www.w3.org/WAI/tutorials/images/decision-tree/)
- [WCAG 2.2: Label in Name](https://www.w3.org/WAI/WCAG22/Understanding/label-in-name.html)
- [Accessible Name and Description Computation 1.2](https://www.w3.org/TR/accname-1.2/)
