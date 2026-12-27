---
name: build-appkit-swiftui-mac-applications
description: Build Mac apps that combine SwiftUI scenes with AppKit where SwiftUI falls short, including menus, responder chain, sandboxed file access, text and window behaviour. Use when a file cannot be reopened after relaunch in the sandbox, menu items stay greyed out, an NSViewRepresentable resets or loops, or a SwiftUI port feels like an iPad app.
license: MIT
metadata:
  subcategory: frameworks
  technologies: swiftui, appkit, swift
  stage: implement
  level: mid
  environment: macos
  tools: xcode, instruments
  outputs: scene structure, appkit bridges, entitlements, menu and window behaviour
  related: structure-swiftui-state-and-observation, mix-uikit-and-swiftui, build-document-based-app-persistence, build-tray-and-menu-bar-apps, sign-and-notarize-macos-apps
  version: '1.0'
  provenance: original
---

# Build Mac applications with AppKit and SwiftUI

End state: an app that behaves like a Mac app (multiple windows, complete menus, keyboard control, restored state) and keeps access to user files across launches while sandboxed.

## Decisions

| Need | Use |
|---|---|
| Settings, forms, sidebars, inspectors | SwiftUI |
| Tables with tens of thousands of rows and column reordering | Try SwiftUI `Table`, measure, fall back to `NSTableView` |
| Rich text editor | `NSTextView` in a representable |
| Panels that float without taking focus | `NSPanel` with `.nonactivatingPanel` |
| Exactly one window (a library or player) | `Window` scene; `WindowGroup` lets users open several |
| File-based documents | `DocumentGroup` for simple formats, `NSDocument` when you need versions, custom save panels or partial reads |

## Workflow

1. **Lay out scenes first**: `WindowGroup(for:)` with a `Codable` identifier per window, a `Settings` scene, and commands. Passing an ID rather than the model lets the system restore windows after a relaunch.
2. **Put actions in the menu bar.** Every toolbar action also needs a menu item with a shortcut. Use `CommandGroup(replacing:)` for standard slots and `@FocusedValue` to reach the front window's state.
3. **Let the responder chain do the work in AppKit parts.** Items with a nil target enable themselves when something in the chain implements the selector. A permanently grey Copy means no focused responder implements `copy(_:)`, not that the menu is wrong.
4. **Bridge views carefully.** Create the view once in `makeNSView`; in `updateNSView`, compare before assigning. Setting `string` on a text view on every update moves the cursor and, through the delegate, can re-enter SwiftUI state in a loop. Keep delegates in the `Coordinator`.
5. **Persist file access with security-scoped bookmarks.** A path string stops working after relaunch under the sandbox. Store `bookmarkData(options: .withSecurityScope)`, resolve it, and balance `startAccessingSecurityScopedResource()` with the stop call. When `bookmarkDataIsStale` is true, create and save a new bookmark immediately.
6. **Add entitlements one by one**, starting from the App Sandbox and `com.apple.security.files.user-selected.read-write`. Bookmarks also need `com.apple.security.files.bookmarks.app-scope`.

## Pitfalls

- **Leaking scoped access.** Unbalanced start calls consume kernel resources, and after enough of them the app can no longer open any new location until it is relaunched.
- **`isReleasedWhenClosed` defaults to true** for windows created in code. Combined with an ARC strong reference it over-releases and crashes on close; set it to `false` unless a window controller manages the window.
- **Touching `layoutManager` on a modern `NSTextView`** switches it permanently from TextKit 2 to the TextKit 1 compatibility path. Use `textLayoutManager` and check for nil.
- **App Nap suspends timers in hidden apps.** Wrap user-visible long work in `ProcessInfo.beginActivity` and end it afterwards. Do not disable napping globally.
- **Testing the sandbox only from Xcode.** The container at `~/Library/Containers` keeps old grants and data, so first-run failures are hidden. Delete the container or use a new user account.
- **`onAppear` as "window opened".** It may fire again when a view is re-inserted, so guard one-time work.

## Verify

- Turn on full keyboard navigation in System Settings and finish the main task without a pointer.
- Open a file outside the container, quit, relaunch: the recent item still opens.
- Run with Reduce Transparency, Increase Contrast and dark appearance, and look at each window.
- Quit with three windows open and relaunch with window restoration enabled; all return with their content.
- Instruments shows no growth after opening and closing a document window 30 times.

## References

- [Accessing files from the macOS App Sandbox](https://developer.apple.com/documentation/security/accessing-files-from-the-macos-app-sandbox)
- [NSViewRepresentable](https://developer.apple.com/documentation/swiftui/nsviewrepresentable)
- [Building and customizing the menu bar with SwiftUI](https://developer.apple.com/documentation/swiftui/building-and-customizing-the-menu-bar-with-swiftui)
- [isReleasedWhenClosed](https://developer.apple.com/documentation/appkit/nswindow/isreleasedwhenclosed)
