---
name: audit-wcag-2-2-conformance
description: Audit a site or app against WCAG 2.2 A and AA with a defined sample, automated scan, manual checks per criterion and a report with evidence and severity. Use when a customer asks for a VPAT or ACR, when a tool reports zero violations and someone calls the product compliant, before an accessibility deadline, or to check the criteria added in 2.2. Not for wiring checks into CI; see automate-accessibility-checks.
license: MIT
metadata:
  subcategory: accessibility
  technologies: wcag, html, axe-core
  stage: test
  level: senior
  environment: browser
  tools: axe-core, screen reader, browser devtools
  outputs: audit scope, findings with criterion and evidence, conformance status per criterion
  related: automate-accessibility-checks, test-with-screen-readers, design-keyboard-interaction-models, write-accessible-names-and-alt-text, build-accessible-color-system
  version: '1.0'
  provenance: original
---

# Audit WCAG 2.2 conformance

End state: each of the 55 level A and AA criteria has a status (supports, partially, does not, not applicable) backed by evidence from named pages, and no claim rests on a scanner alone.

## Discover

Fix the target with whoever owns the obligation. WCAG 2.2 AA is a sensible engineering target, but laws cite specific versions:

- **US state and local government (ADA Title II)**: WCAG 2.1 AA. An interim final rule in April 2026 moved the dates to 26 April 2027 for populations of 50,000 or more, and to 26 April 2028 for smaller entities and special districts.
- **EU**: EN 301 549. Version 3.2.1 uses WCAG 2.1. Version 4.1.1, published in 2026, moves to 2.2; check whether it has been cited in the Official Journal before relying on it.

Legal conclusions need specialist advice.

## Workflow

1. **Define scope**: product version, browsers, assistive technology, languages, third-party content.
2. **Choose the sample**: every template, every step of the key processes, plus some random pages. Conformance applies to full pages and complete processes, so one failing step fails the checkout.
3. **Scan each state**, not each URL: menus open, errors shown, dialogs up, both themes.

   ```js
   import AxeBuilder from '@axe-core/playwright';
   const tags = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'];
   const wcag = await new AxeBuilder({ page }).withTags(tags).analyze();
   const names = await new AxeBuilder({ page }).withRules(['label-content-name-mismatch']).analyze();
   ```

   Read `incomplete` as well as `violations`.
4. **Check by hand** what scanners cannot: keyboard order, meaning of names, error help, reflow, captions, focus after updates.
5. **Test the criteria new in 2.2** explicitly:

   | Criterion | Check |
   |---|---|
   | 2.4.11 Focus Not Obscured (AA) | Tab under sticky headers, footers, cookie bars |
   | 2.5.7 Dragging Movements (AA) | Sort, sliders and maps work with single clicks |
   | 2.5.8 Target Size (AA) | 24 by 24 CSS px, or 24 px circles that do not intersect |
   | 3.2.6 Consistent Help (A) | Help in the same relative order on each page |
   | 3.3.7 Redundant Entry (A) | Nothing asked twice in a process |
   | 3.3.8 Accessible Authentication (AA) | Paste and password managers work; no memory puzzle |

6. **Write findings** with criterion, page, state, steps, actual and expected result, who is affected, capture, suggested fix. Merge repeats into the shared component.
7. **Prioritise** by blocked task first, then reach. Conformance level is not severity.

## Pitfalls

- **axe's `target-size` is off in a default run.** It runs once `wcag22aa` is among the tags. In axe-core 4.14, `label-content-name-mismatch` does not run even when `wcag21a` is requested, so name it.
- **4.1.1 Parsing** was removed in 2.2. Do not report it against that version.
- **A score of 100** means that no automated rule failed in one state.
- **Best-practice rules reported as failures** (heading order, landmarks) weaken the report. Separate them.
- **An overlay widget** does not alter the findings underneath it.
- **Reflow tested only on a phone.** Use a 1280 px window at 400%, equal to 320 CSS px.

## Verify

- A second tester reproduces five random findings from the text alone.
- Each "supports" cites the page and method.
- One complete key process is finished using only a screen reader, and again using only a keyboard.
- Retest fixed items in the state where they failed.

## References

- [WCAG 2.2](https://www.w3.org/TR/WCAG22/)
- [WCAG-EM evaluation methodology](https://www.w3.org/WAI/test-evaluate/conformance/wcag-em/)
- [axe-core rule descriptions](https://github.com/dequelabs/axe-core/blob/develop/doc/rule-descriptions.md)
- [ADA.gov: Title II web rule fact sheet](https://www.ada.gov/resources/2024-03-08-web-rule/)
