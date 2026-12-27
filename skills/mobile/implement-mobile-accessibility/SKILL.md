---
name: implement-mobile-accessibility
description: Make iOS and Android screens work with VoiceOver, TalkBack, large text, switch control and reduced motion, and test them. Use when a screen reader skips or misreads controls, text truncates at large sizes, focus jumps after an update, custom gestures have no alternative, or an accessibility audit fails. Not for web automation; see automate-accessibility-checks.
license: MIT
metadata:
  subcategory: quality
  technologies: swiftui, uikit, jetpack compose, android views
  stage: implement
  level: mid
  environment: ios and android
  tools: accessibility inspector, accessibility scanner, voiceover, talkback
  outputs: corrected semantics, large-text layouts, automated and manual checks
  related: automate-accessibility-checks, write-accessible-names-and-alt-text, build-accessible-color-system, test-mobile-apps-with-maestro-or-appium
  version: '1.0'
  provenance: original
---

# Implement mobile accessibility

End state: a person can complete the main journeys by ear, at the largest text size, and without precise gestures, and automated checks keep it that way.

## Discover

- Choose the three journeys that matter most (sign in, main task, payment) and finish them with the screen reader on and the display covered. This finds more than any scanner.
- List custom-drawn controls. Standard components already carry roles and states.
- Note legal scope. The European Accessibility Act has applied since 28 June 2025 to many consumer services, including e-commerce.

## Workflow

1. **Name, role, state, value.** Every control needs all that apply. Say what it does, without the word "button":

   ```swift
   Button { toggleFavourite() } label: { Image(systemName: "heart") }
       .accessibilityLabel("Favourite")
       .accessibilityAddTraits(isFavourite ? .isSelected : [])
   ```

   ```kotlin
   IconToggleButton(checked = isFavourite, onCheckedChange = onToggle) {
       Icon(Icons.Default.Favorite, contentDescription = "Favourite")
   }
   ```

2. **Group.** A list row should be one stop, not five. Use `accessibilityElement(children: .combine)` or `Modifier.semantics(mergeDescendants = true) {}`.
3. **Expose hidden gestures** such as swipe to delete as custom accessibility actions. They then appear in the VoiceOver rotor and the TalkBack menu.
4. **Headings.** Mark section titles so users can jump between them.
5. **Large text.** Use text styles and `sp`, let containers grow, and switch rows to columns at accessibility sizes. Never fix the height of something containing text.
6. **Dynamic changes.** Android 16 deprecates `announceForAccessibility`. Use a polite live region for status, and a pane title for a new screen area. On iOS post an announcement or move focus with `@AccessibilityFocusState`.
7. **Targets**: 44 by 44 points on iOS, 48 by 48 dp on Android, including the space around small icons.
8. **Preferences.** Respect Reduce Motion, Bold Text and increased contrast.

## Pitfalls

- **Labels containing state**, such as "Favourite, selected", are read twice and go stale. Put state in the trait or semantics.
- **`clearAndSetSemantics` or `accessibilityHidden` on a parent** silently removes every child control.
- **Content behind a custom modal stays reachable.** Mark the overlay with the `.isModal` trait, or use a real dialog.
- **Live regions on fast-changing text**, such as a countdown, make the app unusable. Announce at intervals.
- **Reading order follows layout, not appearance.** Overlays and `zIndex` often put the close button last. Set `traversalIndex` or `accessibilitySortPriority`.
- **Android 14 and later scales fonts non-linearly up to 200%.** Hand-computed `sp` to pixel ratios are wrong there.
- **Cross-platform frameworks**: a tappable view without a role is announced as plain text.

## Verify

- Run Xcode's `try app.performAccessibilityAudit()` in UI tests, and `enableAccessibilityChecks()` in Compose tests. Both miss wrong labels and illogical order.
- Test the largest text on both platforms:

  ```bash
  adb shell settings put system font_scale 2.0
  ```

- Complete each journey with VoiceOver and TalkBack by swiping only, with no exploration by touch.
- Repeat one journey with Switch Access or a hardware keyboard to expose focus traps.
- Include disabled users in usability tests, and keep these checks in the release checklist.

## References

- [Performing accessibility audits for your app](https://developer.apple.com/documentation/accessibility/performing-accessibility-audits-for-your-app)
- [Accessibility testing in Compose](https://developer.android.com/develop/ui/compose/accessibility/testing)
- [How WCAG applies to mobile](https://www.w3.org/TR/mobile-accessibility-mapping/)
