---
name: build-tray-and-menu-bar-apps
description: Build a Windows notification area icon, macOS menu bar item or Linux status notifier that stays visible, matches the theme and offers a fallback. Use when the tray icon disappears after Explorer restarts, is hidden behind the notch or missing on GNOME, looks wrong in dark mode, or its popup menu will not close.
license: MIT
metadata:
  subcategory: integration
  technologies: win32, appkit, swiftui, electron, statusnotifieritem
  stage: implement
  level: mid
  environment: windows, macos, linux
  tools: none
  outputs: status item with menu, theme-aware icons, fallback entry point
  related: run-desktop-background-agents, implement-native-desktop-notifications, build-appkit-swiftui-mac-applications, implement-global-shortcuts-and-input-hooks
  version: '1.0'
  provenance: original
---

# Build tray and menu bar apps

End state: the icon reappears after shell restarts, reads correctly on every background, exposes its functions to keyboard and assistive technology, and is never the only way to reach the app.

## Workflow

1. **Decide what the icon is for.** Status at a glance plus three to six actions is a good fit. If it only launches a window, a normal app shortcut does that better and is not hidden by the OS.
2. **Provide a second entry point.** Launching the app again must open its window or settings. Windows 11 places new icons in the overflow flyout, macOS drops items that do not fit beside the notch without telling the app, and stock GNOME shows none without an extension.
3. **Implement for each platform.**
   - **Windows**: `Shell_NotifyIcon` with `NIM_ADD`, then `NIM_SETVERSION` using `NOTIFYICON_VERSION_4`. Register the `TaskbarCreated` window message and add the icon again when it arrives, which is what restores it after an Explorer crash.
   - **macOS**: `NSStatusItem` held in a strong property, or a SwiftUI `MenuBarExtra` scene (macOS 13 and later; `.menuBarExtraStyle(.window)` for custom content). Set `LSUIElement` to hide the Dock icon.
   - **Linux**: StatusNotifierItem over D-Bus. Detect whether `org.kde.StatusNotifierWatcher` has an owner; if not, show a normal window.
4. **Draw icons for the bar, not the brand.** On macOS supply a monochrome template image about 18 pt high so the system tints it. On Windows provide 16, 20, 24 and 32 px frames, and switch between light and dark versions using the taskbar theme (`SystemUsesLightTheme`), which can differ from the app theme.
5. **Convey state with shape as well as colour**, and put the same text in the tooltip and accessibility label.
6. **Close behaviour**: if closing the window leaves the app running, say so once, and always include Quit in the menu.

## Pitfalls

- **Menu that will not dismiss on Windows.** Call `SetForegroundWindow` on the owner window before `TrackPopupMenu` and post `WM_NULL` to it afterwards. Without this the menu stays until an item is chosen.
- **`guidItem` is tied to the executable's path.** An unsigned build moved to another folder, or a dev and release build sharing a GUID, fails in `NIM_ADD`. Fall back to `uID`.
- **Garbage-collected icon in Electron.** A `Tray` created in a local variable disappears after a while. Keep it in module scope.
- **Click semantics differ.** With a menu attached, macOS opens it on left click and sends no click event; many Linux hosts deliver only menu activation. Put every action in the menu instead of relying on double-click.
- **Animated icons** redraw the bar continuously, and users notice the battery cost. Change frames only on state changes.
- **Ghost icons on Windows** remain until hovered when the process exits without `NIM_DELETE`; send it from the crash-safe shutdown path as well.

## Verify

- End and restart `explorer.exe` from Task Manager. The icon returns within seconds.
- On a notched MacBook, fill the menu bar until the item is hidden and confirm that relaunching the app still gives access to it.
- Test on stock Ubuntu GNOME, Fedora GNOME and KDE Plasma sessions.
- Reach and operate the icon by keyboard: `Win+B` on Windows, `Control+F8` on macOS.
- Switch between light and dark with the app running and look at the icon at 100% and 150% scaling.

## References

- [Shell_NotifyIcon](https://learn.microsoft.com/en-us/windows/win32/api/shellapi/nf-shellapi-shell_notifyiconw)
- [MenuBarExtra](https://developer.apple.com/documentation/swiftui/menubarextra)
- [StatusNotifierItem specification](https://www.freedesktop.org/wiki/Specifications/StatusNotifierItem/)
