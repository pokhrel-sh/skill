---
name: implement-desktop-accessibility-apis
description: Expose custom-drawn desktop controls through UI Automation, NSAccessibility or AT-SPI so screen readers, voice control and test tools can operate them. Use when Narrator, NVDA, VoiceOver or Orca reads "group" or nothing, focus is announced wrongly, a canvas or GPU-rendered UI is invisible to assistive technology, or an audit covers a desktop app.
license: MIT
metadata:
  subcategory: quality
  technologies: ui automation, nsaccessibility, at-spi, qt, wpf, electron
  stage: implement
  level: senior
  environment: windows, macos, linux
  tools: accessibility insights, accessibility inspector, accerciser
  outputs: accessibility tree for custom controls, event notifications, assistive technology test notes
  related: write-accessible-names-and-alt-text, design-keyboard-interaction-models, build-gpu-accelerated-desktop-ui, build-qt-quick-applications, build-winui-and-wpf-applications
  version: '1.0'
  provenance: original
---

# Implement desktop accessibility APIs

End state: each custom control reports role, name, state, value and position, supports its action without a mouse, and announces changes once.

## Workflow

1. **Inspect before coding.** Open the app in Accessibility Insights (Windows), Accessibility Inspector (macOS) or Accerciser (Linux) and list the elements that are missing or named only by class. Standard controls that are merely unlabelled need a property, not a provider.
2. **Prefer composing native controls.** An invisible or restyled native text field gives you IME, selection and screen reader text navigation, which take months to reproduce.
3. **Model a virtual tree for the drawn surface.** Keep one object per logical item with a stable ID, separate from render objects, so that identity survives redraws.
4. **Implement the platform contract.**

   | | Windows UI Automation | macOS | Linux |
   |---|---|---|---|
   | Entry point | Provider returned for `WM_GETOBJECT` | `NSAccessibilityElement` children of the view | AT-SPI over D-Bus, normally through the toolkit |
   | Behaviour | Control patterns: Invoke, Value, Toggle, SelectionItem, Text | `accessibilityPerformPress()`, role and value properties | Action, Value and Text interfaces |
   | Toolkit shortcut | WPF `AutomationPeer` | Override `NSView` accessibility methods | `QAccessibleInterface`, `GtkAccessible` |

   The pattern matters more than the control type: a "button" without Invoke is announced correctly and cannot be pressed by voice control.
5. **Report bounds in screen coordinates.** macOS uses a bottom-left origin, so a frame passed straight from a flipped view puts the VoiceOver cursor on the wrong item. `NSAccessibility.screenRect(fromView:rect:)` converts it.
6. **Raise events for focus, value, structure and selection.** Fire one event for a logical change; an event per redraw makes speech stutter. For status messages use `UiaRaiseNotificationEvent`, or on macOS post an announcement notification with a priority.
7. **Handle virtualised lists.** Expose the full count (`SizeOfSet` with `PositionInSet`, or the row count) even when only visible rows exist, or users hear "1 of 20" in a list of 5,000.

## Pitfalls

- **Provider kept after the window closes.** On `WM_DESTROY` call `UiaReturnRawElementProvider(hwnd, 0, 0, NULL)`, or assistive tools keep references to freed objects.
- **Electron and Chromium build their tree lazily**, only after detecting assistive technology. An automation tool may see an empty window. `app.setAccessibilitySupportEnabled(true)` forces it, at a noticeable CPU cost, so expose it as a setting instead of always enabling it.
- **Calls arrive on another thread in UI Automation** unless the provider sets `ProviderOptions_UseComThreading`. Racing with the renderer produces rare crashes that only screen reader users see.
- **Name containing the role or state.** "Save button" is read as "Save button button", and "Mute, on" goes stale. Keep the state in its own property.
- **Ignoring system settings**: high-contrast themes, reduced motion, text scaling and Increase Contrast each have a query and a change event.

## Verify

- Complete the primary task with the display off, once with NVDA or Narrator and once with VoiceOver. Record each point where you were lost.
- Run Accessibility Insights FastPass and fix all failures.
- Drive the same task from a UI Automation or XCUITest script that uses only roles and names; it doubles as a regression test.
- Windows Voice Access "click NAME" works for every visible command.
- Watch the event stream while typing in a large document. The rate follows user actions and not frames.

## References

- [UI Automation provider programmer's guide](https://learn.microsoft.com/en-us/windows/win32/winauto/uiauto-providerportal)
- [Accessibility for AppKit](https://developer.apple.com/documentation/appkit/accessibility-for-appkit)
- [QAccessibleInterface](https://doc.qt.io/qt-6/qaccessibleinterface.html)
