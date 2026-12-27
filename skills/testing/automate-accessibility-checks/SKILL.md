---
name: automate-accessibility-checks
description: Add axe-based accessibility checks to component and browser tests with the right WCAG tags, state coverage and a ratchet for existing violations, and know what they cannot detect. Use when an audit is due, axe reports zero violations but keyboard users are stuck, contrast is never flagged in jsdom, or an old app has hundreds of violations and CI must not go red on day one. Not for manual assistive technology checks; see test-with-screen-readers.
license: MIT
metadata:
  subcategory: e2e
  technologies: axe-core, playwright, javascript
  stage: test
  level: mid
  environment: browser, ci
  tools: axe-core, playwright, eslint
  outputs: axe scans per ui state, violation baseline, keyboard tests, manual checklist
  related: test-with-screen-readers, build-accessible-modal-and-menu-components, write-accessible-names-and-alt-text, write-stable-playwright-tests
  version: '1.0'
  provenance: original
---

# Automate accessibility checks

End state: new violations fail the build, known ones shrink, important UI states are scanned, and everyone knows which criteria still need a person.

## Workflow

1. **Layer three checks.** `eslint-plugin-jsx-a11y` for static mistakes, axe in component tests for names and roles, axe in a real browser for contrast and layout. jsdom has no layout, so contrast is never evaluated there.
2. **Choose tags explicitly.**

   ```ts
   import { test, expect } from '@playwright/test'
   import AxeBuilder from '@axe-core/playwright'

   test('checkout with errors has no known violations', async ({ page }) => {
     await page.goto('/checkout')
     await page.getByRole('button', { name: 'Pay' }).click()
     await expect(page.getByRole('alert')).toBeVisible()
     const results = await new AxeBuilder({ page })
       .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'])
       .analyze()
     expect(results.violations).toEqual([])
   })
   ```

   Tags are not cumulative: `wcag21aa` does not include `wcag2aa`. With no tags, axe adds `best-practice` rules that are not WCAG failures, and leaves out the WCAG 2.2 rule `target-size`, which is off by default. Naming `wcag22aa` turns it on.
3. **Scan states, not URLs.** Axe skips hidden content. Scan with the menu open, the dialog open, validation errors shown, dark theme on, and at 320 px width.
4. **Ratchet existing debt.** Store a fingerprint per violation (rule id plus target selector) and fail on any that is not in the stored list. Delete entries as they are fixed. Avoid `.exclude(selector)`: it disables *every* rule for that element and all its descendants.
5. **Look at `incomplete`.** Results axe could not decide, such as text over a gradient or image, go there and not to `violations`. Report the count and review it once per screen.
6. **Script the keyboard**, which axe does not: tab through the page, assert focus order with `toBeFocused()`, check that Escape closes the dialog and focus returns to its trigger, and that focus is not trapped elsewhere.
7. **Schedule manual checks** for what remains: meaningful alternative text, reading order, announcements, zoom to 400%, captions.

## Decisions

- Block on `violations` for the A and AA tags. Report best-practice rules without blocking.
- Fix in shared components first. One wrong `Button` can account for most of the count, so group by rule and component before estimating.
- A legal conformance claim (ADA in the US, the European Accessibility Act, EN 301 549) needs a human audit. A clean scan is not evidence of conformance.

## Pitfalls

- **Scanning before the page is ready** gives an empty, perfect result. Assert a landmark or heading first.
- **Fade-in animation** lowers contrast at the moment of the scan. Set `reducedMotion: 'reduce'` and wait for the end state.
- **`aria-label` added to silence a rule** on a `div` with a click handler. The violation is gone and the control still cannot be reached by keyboard.
- **Selectors with generated class names** in the baseline change on each build, and old issues look new.
- **Testing by `getByRole` alone** proves that a name exists, not that it makes sense.

## Verify

- Remove a form label, set text to `#999` on white and shrink one of two adjacent buttons to 16 px. Three separate rules fail.
- Unplug the mouse and complete the main journey.
- The stored list only gets shorter over successive releases.

## References

- [Playwright accessibility testing](https://playwright.dev/docs/accessibility-testing)
- [axe-core rule descriptions](https://github.com/dequelabs/axe-core/blob/develop/doc/rule-descriptions.md)
- [axe-core API: results and tags](https://github.com/dequelabs/axe-core/blob/develop/doc/API.md)
