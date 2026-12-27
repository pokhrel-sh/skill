---
name: design-onboarding-flows
description: Get new users to their first real result quickly by finding the activation event, deferring setup, teaching in context and timing permission prompts. Use when signups do not return, when a product tour is skipped, when setup asks for ten things before showing value, or when permission prompts are mostly denied. Not for games; see design-player-onboarding. Not for blank screens after setup; see design-empty-states.
license: MIT
metadata:
  subcategory: components
  technologies: any
  stage: design
  level: mid
  environment: browser, mobile
  tools: product analytics
  outputs: activation definition, onboarding flow, permission timing plan, experiment plan
  related: design-empty-states, map-user-journeys-and-task-flows, design-player-onboarding, analyze-ab-tests, design-forms-that-prevent-errors
  version: '1.0'
  provenance: original
---

# Design onboarding flows

End state: most new accounts reach one meaningful result in the first session, and each question asked before that point is needed to produce it.

## Discover

- **Find the activation event from data.** Compare retained with lost accounts, and list early actions that separate them ("invited one teammate", "sent first invoice"). It is a correlation. Treat it as a hypothesis for an experiment, not a proven cause.
- Measure time from signup to that event at the median and 75th percentile, and the drop at each step.
- Watch three people sign up with their own data. Tours look fine on demo accounts.

## Workflow

1. **List every step before activation** and mark it as required for the result, required by law, or wanted by us. Move the last group after activation.
2. **Let people see value before an account** where possible: a demo, an editable sample, a result that asks to be saved.
3. **Ask at most two or three setup questions**, only where the answer visibly changes what comes next. If the answer changes nothing, remove the question.
4. **Start from something**: import, template or sample data, rather than an empty editor.
5. **Teach at the point of use.** One hint beside the control when it first matters, dismissed for good after use.
6. **Offer a checklist of three to five items** for products with real setup. Tick what is already done, order by dependency, allow hiding, and make each item link to the real screen.
7. **Time permission prompts.** Trigger them from an action that needs them. Explain first in your own screen, then call the system prompt.
8. **Plan the return**: a message that refers to the unfinished thing and links straight to it.

## Decisions

- **Wizard** if later steps cannot be right without earlier answers (tax region, data source). **Checklist** if order is free. **Nothing** if the interface can be used without help.
- **Invited users skip the owner's setup.** They need context on the workspace and the item they were invited to.
- **Email verification** can wait until sending, sharing or paying, unless abuse makes it necessary at the start.

## Pitfalls

- **iOS shows a system permission prompt once.** After a denial, asking again returns immediately without a dialog, so an early prompt costs the feature. On Android 11 and later, a second denial has the same effect. Provide a path to system settings.
- **Tours that point at controls in sequence** teach positions, not purpose, and break when the layout changes.
- **Puzzles and transcribing codes at sign-in** can fail WCAG 3.3.8 (AA). Allow password managers, paste and one-time-code autofill.
- **Optimising completion of onboarding** rather than retention. Removing the skip link raises the first and hurts the second.
- **Sample data mixed with real data** in reports and notifications.
- **State stored on the device only**, so that hints reappear on every new browser.

## Verify

- Time a newcomer with their own data from landing to the activation event, without help.
- Quit at every step and come back on another device. Progress and answers survive.
- Deny every permission. The product stays usable, and the denied feature explains how to enable it.
- Ship as an experiment with week-four retention as the primary metric, not completion rate.

## References

- [Apple HIG: Onboarding](https://developer.apple.com/design/human-interface-guidelines/onboarding)
- [Android: Request runtime permissions](https://developer.android.com/training/permissions/requesting)
- [WCAG 2.2: Accessible Authentication (Minimum)](https://www.w3.org/WAI/WCAG22/Understanding/accessible-authentication-minimum.html)
