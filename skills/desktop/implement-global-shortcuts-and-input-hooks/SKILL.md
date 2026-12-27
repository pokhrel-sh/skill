---
name: implement-global-shortcuts-and-input-hooks
description: Register system-wide hotkeys and, only when unavoidable, low-level input hooks, handling conflicts, permissions, layouts and Wayland. Use when a hotkey fails with ERROR_HOTKEY_ALREADY_REGISTERED, stops working after a while, is dead while an admin window has focus, needs Accessibility permission on macOS, or does nothing on Wayland.
license: MIT
metadata:
  subcategory: integration
  technologies: win32, appkit, coregraphics, wayland, x11
  stage: implement
  level: senior
  environment: windows, macos, linux
  tools: none
  outputs: hotkey service, conflict and permission ui, hook watchdog
  related: design-keyboard-interaction-models, build-tray-and-menu-bar-apps, run-desktop-background-agents, conduct-privacy-impact-assessment
  version: '1.0'
  provenance: original
---

# Implement global shortcuts and input hooks

End state: a user-configurable hotkey that needs the least permission possible, reports conflicts instead of ignoring them, and recovers when the system disables it.

## Decisions

| Goal | Windows | macOS | Linux |
|---|---|---|---|
| Fixed chord triggers an action | `RegisterHotKey` | Carbon `RegisterEventHotKey`, no permission prompt | `XGrabKey` on X11; GlobalShortcuts portal on Wayland |
| Observe keys or mouse everywhere | Raw Input with `RIDEV_INPUTSINK` | Listen-only `CGEventTap`, needs Input Monitoring | Not available to ordinary Wayland clients |
| Change or swallow events | `WH_KEYBOARD_LL` | Active `CGEventTap`, needs Accessibility | evdev and uinput daemon with elevated rights |

Start at the top row. A keyboard hook in an app that needs one hotkey triggers antivirus heuristics, a permission prompt and a privacy review for no benefit.

## Workflow

1. **Make the binding configurable from the first release**, and allow it to be empty. Any default you choose collides with something.
2. **Surface registration failure.** `RegisterHotKey` returns `ERROR_HOTKEY_ALREADY_REGISTERED` (1409) when another program owns the chord. Show it beside the setting, not in a log.
3. **Pass `MOD_NOREPEAT`** so holding the keys does not fire repeatedly. Avoid `F12` alone, which is reserved for the debugger.
4. **Store physical and displayed keys separately.** Shortcuts by position should save the scan code; mnemonics should save the character. Re-render labels on a layout change.
5. **On Wayland use the `org.freedesktop.portal.GlobalShortcuts` portal.** You propose a `preferred_trigger`, the compositor or the user decides, and you must display whatever comes back. Check that the interface exists, because support varies by desktop, and otherwise document how to bind a CLI command in the desktop's settings.
6. **If you need a hook, keep the callback empty.** Run it on a dedicated thread with a message loop, copy the event to a queue and return.
7. **Add a watchdog.** Windows removes a hook that exceeds the timeout (at most 1000 ms since Windows 10 1709) and never tells you. macOS sends `kCGEventTapDisabledByTimeout`; call `CGEventTapEnable` when it arrives. Reinstall on session unlock and resume.

## Pitfalls

- **`Ctrl+Alt` is AltGr** on many European layouts. A `Ctrl+Alt+E` hotkey prevents German users from typing the euro sign.
- **Elevated foreground windows** hide input from a normal-integrity process. This is user interface privilege isolation, not a bug; do not run the whole app as administrator to get around it.
- **Secure input on macOS** (password fields, some terminals) blocks taps for everyone while active. Detect it with `IsSecureEventInputEnabled()` and tell the user which state they are in.
- **X11 grabs are exact about lock keys.** Grab again with Num Lock and Caps Lock masks added, or the shortcut dies when either is on.
- **Permission granted to an old build.** macOS ties consent to the code signature, so ad-hoc re-signed development builds lose it each time while Settings still shows the switch on. Remove the entry and add it again.
- **Recording keystrokes in logs or telemetry.** Match the chord in memory and discard everything else, including in crash dumps.

## Verify

- Register the same chord from a second program first; your settings page explains the conflict.
- Block the hook thread with a debugger for several seconds, resume it, and confirm that the watchdog restores function.
- Test with German, Japanese and US layouts, with Num Lock on and off.
- Lock, unlock, sleep and wake the machine; the hotkey still fires once per press.
- On GNOME and KDE Wayland sessions the feature works or explains its absence.

## References

- [RegisterHotKey](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-registerhotkey)
- [LowLevelKeyboardProc](https://learn.microsoft.com/en-us/windows/win32/winmsg/lowlevelkeyboardproc)
- [GlobalShortcuts portal](https://flatpak.github.io/xdg-desktop-portal/docs/doc-org.freedesktop.portal.GlobalShortcuts.html)
- [CGEvent and event taps](https://developer.apple.com/documentation/coregraphics/cgevent)
