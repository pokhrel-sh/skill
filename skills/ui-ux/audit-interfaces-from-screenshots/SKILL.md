---
name: audit-interfaces-from-screenshots
description: Review an interface by capturing it at chosen widths, themes and states, looking at the images at legible scale, and confirming each suspicion with measurements from the live page. Use when asked to critique, check or "look at" a UI, when code compiles but nobody has seen the result, or when a review consists of vague taste remarks. Not for pixel regression in CI; see test-visual-regressions. Not for legal conformance; see audit-wcag-2-2-conformance.
license: MIT
metadata:
  subcategory: evaluation
  technologies: playwright, css
  stage: test
  level: mid
  environment: browser
  tools: playwright, image viewer
  outputs: capture set, ranked findings with crops and measurements
  related: test-visual-regressions, polish-interface-details, establish-visual-hierarchy, audit-wcag-2-2-conformance, avoid-generic-ai-interface-aesthetics
  version: '1.0'
  provenance: original
---

# Audit interfaces from screenshots

End state: a ranked list in which each item has a crop, a measured value, a reason it matters to a user, and a proposed change.

## Workflow

1. **Agree on screens and tasks**, then build the capture matrix: widths 375 and 1440 at least, light and dark, plus filled, empty, error, loading and menu-open states. Ten well-chosen captures beat a hundred defaults.
2. **Stabilise before capturing**: seeded data, fixed clock, fonts loaded, movement ended.

   ```js
   const context = await browser.newContext({
     viewport: { width: 1440, height: 900 }, deviceScaleFactor: 2,
     colorScheme: 'dark', reducedMotion: 'reduce',
   });
   const page = await context.newPage();
   await page.goto(url);
   await page.evaluate(() => document.fonts.ready);
   await page.screenshot({ path: 'home-1440-dark.png', animations: 'disabled' });
   ```

3. **View in viewport-sized pieces.** A full-page image of 1440 by 6000 is shrunk when opened by a person or a vision model, and 12 px text turns to mush. Capture by scrolling, or crop with `clip` or a locator's screenshot.
4. **Make three passes, writing before measuring**: at a glance (what is first, what is this for), by region (alignment, grouping, consistency), in detail (edges, truncation, states).
5. **Turn suspicions into numbers** from the page: `getBoundingClientRect` for gaps and edges, computed styles for colour and type.

   ```js
   const small = await page.evaluate(() =>
     [...document.querySelectorAll('a[href],button,input,select,textarea,[role=button]')]
       .map(e => [e, e.getBoundingClientRect()])
       .filter(([, r]) => r.width && (r.width < 24 || r.height < 24))
       .map(([e, r]) => `${Math.round(r.width)}x${Math.round(r.height)} ${e.outerHTML.slice(0, 80)}`));
   ```

6. **Operate it.** Hover, tab, submit empty, open the longest menu. A still image shows neither focus nor feedback.
7. **Report** by effect on the task: blocks, misleads, slows, looks careless. Combine repeats under their common cause, and cap the list at about fifteen.

## Finding format

```text
[Misleads] Checkout 375 light: total and delivery fee have equal weight
Evidence: both 16px/400 #111; gap 8px, same as between line items
Effect: testers read the fee as the total
Change: total 20px/600, 24px above; fee stays
```

## Pitfalls

- **Judging colour contrast by eye** or by sampling antialiased pixels. Read declared colours and compute; sample pixels only over images.
- **Full-page capture artefacts.** Sticky bars appear mid-page, `100vh` sections stretch, lazy images stay blank. Confirm in a normal viewport before reporting.
- **Inventing details.** Describe only what a crop shows. If a label is unreadable, recapture it larger.
- **Two-pixel complaints** first, while the main action is below the fold.
- **Reporting a design-system decision** as a defect on one page. Check whether siblings share it.
- **Small inline links in the list above.** Links within a sentence are exempt from WCAG 2.5.8; filter them out manually.
- **Captures hold real customer data.** Use seeded accounts.

## Verify

- Every finding has a crop and a value, and someone else can reproduce it from the state, width and theme given.
- Remove any item for which you cannot name the affected user or task.
- After fixes, recapture the same matrix and place before and after side by side. Check that no other capture became worse.

## References

- [Playwright: Screenshots](https://playwright.dev/docs/screenshots)
- [Playwright: page.screenshot options](https://playwright.dev/docs/api/class-page#page-screenshot)
- [WCAG 2.2: Target Size (Minimum)](https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html)
