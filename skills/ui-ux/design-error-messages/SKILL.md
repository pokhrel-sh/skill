---
name: design-error-messages
description: Write and place error messages that say what happened, what survived and what to do next, with a catalogue that maps codes to copy. Use when users see "Something went wrong", "Invalid input" or a raw exception, when support cannot identify an error from a screenshot, when toasts disappear before they are read, or when errors blame the user. Not for field layout and validation timing; see design-forms-that-prevent-errors.
license: MIT
metadata:
  subcategory: components
  technologies: html, any
  stage: design
  level: junior
  environment: any
  tools: request mocking, support tickets
  outputs: error catalogue, message templates, placement rules
  related: design-forms-that-prevent-errors, design-destructive-action-safeguards, design-empty-states, internationalize-frontend-with-icu-messages, test-with-screen-readers
  version: '1.0'
  provenance: original
---

# Design error messages

End state: a user can recover without contacting anyone where recovery is possible, and otherwise can give support a reference that finds the log entry.

## Discover

- Pull error responses by code and count from logs, and pair them with ticket volume. Ten codes usually make up most of what people see.
- Search the source for the generic string and list each call site, including `catch` blocks that swallow the cause.

## Workflow

1. **Build the catalogue**, one row per code: trigger, who can fix it (user, their admin, us, time), what was saved, message, action, placement.
2. **Write in this order**: what failed in the user's terms, why if it helps them, what to do. Leave out "sorry", "oops", "please" and "invalid".

   | Before | After |
   |---|---|
   | Invalid date | Enter a return date after 14 May 2026 |
   | Upload failed (413) | This file is 48 MB. The limit is 25 MB. Compress it or share a link |
   | Something went wrong | We could not save your changes. They are still on this page. Try again |
   | Forbidden | Only workspace owners can remove members. Ask Priya or Sam |

3. **Say whether the action happened** if that is uncertain. After a payment timeout: "We don't know yet if the payment went through. Check Orders before trying again."
4. **Place by scope**: field errors beside the field; action errors beside the button; page failures in the content area; connection loss as one persistent banner.
5. **Give the action a specific verb** and make it do the thing, such as "Choose another file".
6. **Attach a reference** for failures on your side: a short request ID that can be selected and copied, small, below the message.
7. **Expose it to assistive technology.** Tie field errors by `aria-describedby` with `aria-invalid="true"`; announce others with `role="alert"` once. WCAG 3.3.1 (A) needs the item identified and the error described in text; 3.3.3 (AA) needs a suggested fix if one is known.

## Decisions

- **Toast** only if the message can be missed without harm and its action exists elsewhere. Never auto-dismiss an error.
- **Modal** only if nothing can continue until it is resolved.
- **Error summary on submit** for forms longer than one screen: it links to each field, takes focus, and the page title starts with "Error: ".
- **Silent automatic retry** for idempotent reads. Show a message from the second failure onwards.
- **Vague on purpose** for sign-in and password reset. Say "If that address has an account, we sent a link", so accounts cannot be enumerated.

## Pitfalls

- **Server text rendered directly** leaks table names and stack traces, and cannot be translated. Map codes on the client, with a fallback for unknown codes that still shows the reference.
- **Sentences built by concatenation** ("Invalid " + field) break grammar in other languages.
- **Blaming the network** for a 500. People then restart their router.
- **"Contact your administrator"** shown to the administrator.
- **Red border only**: invisible to some and meaningless without text.
- **Repeating the rule after the fact** when it could have stood beside the field from the start.

## Verify

- Trigger each catalogue row through mocks and capture it. No capture shows the generic fallback.
- Give the captures to someone who has not used the feature. They state the next step for each.
- Paste a reference from the interface into the log search; it finds one request.
- Listen to a failing submission with a screen reader: it is announced once, not three times.
- Compare ticket counts per code a month before and after.

## References

- [GOV.UK Design System: Error summary](https://design-system.service.gov.uk/components/error-summary/)
- [GOV.UK Design System: Error message](https://design-system.service.gov.uk/components/error-message/)
- [WCAG 2.2: Error Identification](https://www.w3.org/WAI/WCAG22/Understanding/error-identification.html)
