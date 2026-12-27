---
name: design-forms-that-prevent-errors
description: Design form fields, order, formats, validation timing and recovery so people finish on the first try and never lose typed data. Use when a form has high abandonment, when users retype cards, dates or phone numbers rejected for formatting, when errors appear while they are still typing, or when a disabled submit button gives no reason. Not for form state code; see architect-complex-form-state. Not for message wording; see design-error-messages.
license: MIT
metadata:
  subcategory: components
  technologies: html
  stage: design
  level: mid
  environment: browser, mobile
  tools: browser devtools, field-level analytics
  outputs: field specification table, validation timing rules, tested form
  related: design-error-messages, architect-complex-form-state, design-destructive-action-safeguards, map-user-journeys-and-task-flows, design-touch-interfaces
  version: '1.0'
  provenance: original
---

# Design forms that prevent errors

End state: each field has a named consumer, accepts every reasonable way of writing its value, and a failed submission keeps all input and says exactly what to fix.

## Workflow

1. **Challenge each field**: who uses the answer, what happens if it is absent, can it be derived or asked later? Delete or defer any without an owner.
2. **Write a field table** before drawing:

   | Column | Example |
   |---|---|
   | Label | Phone number |
   | Why, if not obvious | So the courier can call |
   | Accepts | +44 20 7946 0958, 02079460958, spaces, dashes, brackets |
   | Stored as | E.164 |
   | Control | `type="tel" autocomplete="tel"` |
   | Rejects when | Fewer digits than any plan for the country |

3. **Normalise rather than reject.** Trim spaces, strip separators, uppercase postcodes, accept either decimal mark if the locale is known. The user should never format on the machine's behalf.
4. **Pick the control by number of options**: 2-5 as visible radios, 6-15 as a select, more as a searchable combobox. A birth date is three text inputs, not a calendar.
5. **Lay out in one column** with labels above fields. Field width hints at length: a 5-digit code should not get a 600 px box.
6. **Mark the minority.** If most fields are required, write "(optional)" on the rest.
7. **Set `autocomplete` tokens**; WCAG 1.3.5 (AA) requires the purpose of fields about the user to be programmatically determinable. Use `new-password`, `current-password` and `one-time-code` so that managers work.
8. **Validate at the right time**: on blur for format, on submit for missing values. Once a field has shown an error, re-check on each keystroke so it clears as soon as it is fixed.
9. **Keep submit enabled.** On failure, move focus to an error summary or the first invalid field.
10. **Save drafts** for anything over about two minutes, and warn before a session expires.

## Decisions

- **Split into steps** when questions branch or the page exceeds two phone screens per topic. Each step saves; back never clears.
- **Inline availability checks** (usernames, coupon codes) run after a pause of roughly 500 ms, and never block submission if the check itself fails.
- **Review page before commit** for legal, financial or data-deleting submissions. WCAG 3.3.4 (AA) requires that such actions be reversible, checked or confirmed.

## Pitfalls

- **`type="number"` for things that are not quantities.** Scrolling can change the value, leading zeros vanish, and long identifiers get rounded. Use text with `inputmode="numeric"`.
- **`maxlength` truncates a pasted value silently.** Accept the paste, then explain.
- **Placeholder as the only label** disappears while typing. axe-core does not flag it, because a placeholder counts as a name fallback.
- **Blocked paste** on password, email or code fields fails users of password managers, and can fail WCAG 3.3.8 (AA).
- **Name rules** such as "letters only" reject O'Brien, Nguyễn and mononyms.
- **Error text under the on-screen keyboard.** Put it between label and input.

## Verify

- Fill the form with a browser's autofill; every field lands correctly.
- Paste values with leading spaces, dashes and country prefixes; all are accepted.
- Submit empty: focus moves, each problem is listed, no typed value is lost. Repeat with the network off.
- Complete it one-handed on a phone and by keyboard alone.
- Track field-level error rate and time; the worst field changes after release.

## References

- [GOV.UK Design System: Text input](https://design-system.service.gov.uk/components/text-input/)
- [MDN: autocomplete attribute](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/autocomplete)
- [WCAG 2.2: Accessible Authentication (Minimum)](https://www.w3.org/WAI/WCAG22/Understanding/accessible-authentication-minimum.html)
- [WCAG 2.2: Error Prevention](https://www.w3.org/WAI/WCAG22/Understanding/error-prevention-legal-financial-data.html)
