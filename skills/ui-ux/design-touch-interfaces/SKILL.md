---
name: design-touch-interfaces
description: Design for fingers on phones, tablets, kiosks and touch laptops, covering target size and spacing, reach, gestures with visible equivalents, system edge conflicts and the on-screen keyboard. Use when users mis-tap neighbouring controls, when a swipe triggers Back, when hover-only actions cannot be found, or when the keyboard hides the submit button. Not for width behaviour; see design-responsive-layouts.
license: MIT
metadata:
  subcategory: contexts
  technologies: css, ios, android
  stage: design
  level: mid
  environment: mobile, browser
  tools: physical devices, browser devtools
  outputs: touch specification, gesture map with alternatives, device test notes
  related: design-responsive-layouts, design-forms-that-prevent-errors, implement-mobile-accessibility, design-purposeful-motion, design-game-interfaces
  version: '1.0'
  provenance: original
---

# Design touch interfaces

End state: each control can be hit first time by a thumb on a moving bus, and no function depends on a gesture that nobody mentions.

## Workflow

1. **Set the target size**: aim for 44 pt on iOS and 48 dp on Android. The WCAG 2.5.8 (AA) figure of 24 CSS px is the conformance floor, not a comfortable size. Windows guidance is about 7.5 mm square.
2. **Extend the hit area without enlarging the drawing**, with padding or a pseudo-element, and check that extended areas do not overlap.
3. **Space by consequence.** Leave at least 8 px between neighbours, and more between a common and a destructive action. Apple suggests about 12 pt around controls with a visible shape and 24 pt around those without.
4. **Place by reach and by eye**: primary actions low on phones, on the sides on tablets held with two hands. Remember that the finger hides what is under it, so show values above the touch point while dragging.
5. **Give every gesture a visible route.** Swipe to delete also exists in a menu or an edit mode. WCAG 2.5.1 (A) covers path and multi-finger gestures, 2.5.7 (AA) dragging, 2.5.4 (A) shaking and tilting.
6. **Commit on release.** Let people slide off to cancel (WCAG 2.5.2, A).
7. **Respond at touch-down** with a pressed state, even though the action fires on release.
8. **Respect system areas**: `env(safe-area-inset-bottom)` with `viewport-fit=cover`, home indicator, notches, back-swipe edges.
9. **Plan for the keyboard**: which `inputmode`, which `enterkeyhint`, what stays visible above it.

## Decisions

- **Long press** only as a shortcut for something available elsewhere.
- **Carousels** need visible next and previous controls, or a partly visible next item, and must sit away from the edges.
- **Pull to refresh** for feeds ordered by time; elsewhere it fires by accident.
- **Two sizes on hybrid laptops**: enlarge targets under `@media (any-pointer: coarse)`, rather than by screen width.

## Pitfalls

- **Edge gestures lose to the system.** iOS and Android both use the screen edges for back navigation. Android honours exclusion areas only up to a 200 dp vertical limit, so a full-height edge drawer cannot be protected.
- **Sticky hover.** After a tap, browsers keep `:hover` applied. Guard hover styles with `@media (hover: hover)`.
- **iOS Safari zooms when a focused input has text under 16 px.**
- **`user-scalable=no`** takes zoom away from people who need it. For double-tap delay on controls use `touch-action: manipulation`.
- **Custom drags that ignore `pointercancel`** leave items stuck when the browser takes over for scrolling. Set `touch-action` to the axis you do not handle, such as `pan-y`.
- **Bottom-fixed buttons behave differently with the keyboard open.** Chrome on Android can resize the layout through `interactive-widget=resizes-content`; iOS Safari does not support it, so use the `visualViewport` API or keep the button in the flow.
- **Scroll chaining** from a sheet to the page beneath. Set `overscroll-behavior: contain`.

## Verify

- Measure rendered boxes of all controls at 375 px width; list anything under 44 px, and separately anything under 24.
- On a real phone, one-handed and walking, perform 20 taps on the densest screen. Note misses; more than one calls for a change.
- Start swipes at the very edge and 30 px inside. Each does one predictable thing.
- Focus the last field in a form. It and the submit control are visible or one scroll away.
- Try with a case, a screen protector and the largest system text size.

## References

- [Apple HIG: Accessibility, control sizes](https://developer.apple.com/design/human-interface-guidelines/accessibility)
- [Android: Gesture navigation](https://developer.android.com/develop/ui/views/touch-and-input/gestures/gesturenav)
- [WCAG 2.2: Target Size (Minimum)](https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html)
- [WCAG 2.2: Dragging Movements](https://www.w3.org/WAI/WCAG22/Understanding/dragging-movements.html)
