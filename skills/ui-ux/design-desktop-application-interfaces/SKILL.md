---
name: design-desktop-application-interfaces
description: Design windows, menus, shortcuts, dialogs, title bars, multi-window state and platform conventions for macOS, Windows and Linux apps, native or web-based. Use when an Electron or Tauri app "feels like a website", when copy and paste do not work on Mac, when windows reopen off-screen, when users miss a menu bar or right-click menu. Not for choosing the toolkit; see choose-desktop-application-framework.
license: MIT
metadata:
  subcategory: contexts
  technologies: electron, tauri, macos, windows, linux
  stage: design
  level: mid
  environment: desktop
  tools: virtual machines, multiple displays
  outputs: command inventory, menu and shortcut specification, window behaviour rules, platform difference table
  related: choose-desktop-application-framework, implement-desktop-accessibility-apis, design-keyboard-interaction-models, design-high-density-professional-interfaces, build-tauri-applications
  version: '1.0'
  provenance: original
---

# Design desktop application interfaces

End state: commands are in the places the platform taught people to look, windows return where they were left, and differences between systems are deliberate and written down.

## Workflow

1. **Make a command inventory**: name, enabled condition, shortcut per platform, menu location, toolbar and context menu presence. Every command lives in one registry, so all surfaces agree on its label and availability.
2. **Build the menus from it.** On macOS the menu bar is mandatory in practice, being where people search for commands through Help. On Windows and Linux a compact app may use a single menu button, if shortcuts remain discoverable.
3. **Apply the platform table**:

   | | macOS | Windows |
   |---|---|---|
   | Settings | App menu, Cmd+, | File or gear; no universal shortcut |
   | Redo | Cmd+Shift+Z | Ctrl+Y, commonly also Ctrl+Shift+Z |
   | Dialog buttons | Confirm at far right | Confirm to the left of Cancel |
   | Closing the last window | App usually keeps running | App usually exits |
   | Control size | 28 pt default, 20 pt minimum | About 32 epx for pointer, 40 for touch |
   | Rename in lists | Return | F2 |

4. **Specify window behaviour**: minimum size, what is saved (size, position, display, maximised, split positions), one or many documents, what opens on second launch.
5. **Restore positions safely.** Before showing, check that the saved rectangle still intersects a connected display; otherwise centre on the main one.
6. **Treat the title bar as native**: draggable empty space, double-click to zoom or maximise, room for system buttons, dimmed look when inactive.
7. **Support the desktop's own verbs**: drag files in and out, right-click, multi-select with Shift and Ctrl or Cmd, copying as rich and plain text, printing, open with, recent files.
8. **Prefer panels and inline editing to modal dialogs.** If modal, attach it to its window rather than the whole app.

## Decisions

- **Custom title bar** only if tabs or search truly need the space. It obliges you to handle inactive state, right-to-left, high contrast and Windows 11 snap layouts, which appear only if the maximise button is reported to the system.
- **Tray or menu bar icon** when the app works while closed. Closing to the tray needs a first-time notice and a true quit.
- **Autosave with version history** instead of "Save changes?" for documents the app owns; explicit saving for files shared with other programs.

## Pitfalls

- **Electron on macOS loses Cmd+C, Cmd+V and Cmd+A** in text fields when a custom application menu lacks the Edit roles. Include `{ role: 'editMenu' }`.
- **Web habits that expose the wrapper**: text selection across buttons, link cursor on controls, dragged ghost images, a page-wide bounce, a reload shortcut in production.
- **Ellipses have meaning**: "Export…" asks for more input, "Export" acts immediately.
- **Hidden unavailable commands** make people think they imagined them. Dim them, and explain why in a tooltip or status line.
- **Shortcuts taken by the system** or by accents typed with Option on macOS.
- **Fractional scaling** at 125% or 150% on Windows blurs hairlines and bitmaps. Mixed-scale monitors reveal it when a window is dragged across.
- **Focus theft** when background work finishes. Badge or notify instead.

## Verify

- Unplug the second monitor while the app is closed and launch it. The window is visible.
- Do an hour's work on each system with only keyboard and menus. List every reflex that failed.
- Drag the window between a 100% and a 150% display; text and icons stay sharp.
- Use Windows contrast themes and macOS increased contrast. Borders, focus and title bar remain visible.
- Compare menu labels, toolbar tooltips and palette entries for the same command: identical.

## References

- [Apple HIG: The menu bar](https://developer.apple.com/design/human-interface-guidelines/the-menu-bar)
- [Microsoft: Support snap layouts for desktop apps](https://learn.microsoft.com/en-us/windows/apps/desktop/modernize/ui/apply-snap-layout-menu)
- [Electron: Menu and roles](https://www.electronjs.org/docs/latest/api/menu)
- [Electron: Custom title bar](https://www.electronjs.org/docs/latest/tutorial/custom-title-bar)
