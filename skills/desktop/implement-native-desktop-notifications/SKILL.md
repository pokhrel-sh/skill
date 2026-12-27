---
name: implement-native-desktop-notifications
description: Show operating system notifications whose clicks work after the app has quit, with correct identity, permission and fallback. Use when toasts never appear for an unpackaged, elevated or unsigned build, clicks on old notifications do nothing, banners are missing while the app is in front, or Electron on macOS emits a failed event. Not for server push delivery; see implement-reliable-push-notifications.
license: MIT
metadata:
  subcategory: integration
  technologies: windows app sdk, usernotifications, d-bus, electron
  stage: implement
  level: mid
  environment: windows, macos, linux
  tools: none
  outputs: notification service, activation handler, permission and settings flow
  related: implement-reliable-push-notifications, build-multichannel-notification-system, build-tray-and-menu-bar-apps, register-file-associations-and-deep-links
  version: '1.0'
  provenance: original
---

# Implement native desktop notifications

End state: each notification carries a stable ID and a route, a click opens that route whether the app is running or not, and a denied permission changes the UI rather than failing quietly.

## Workflow

1. **Fix identity before writing UI code.** Almost every "nothing appears" report comes from it.

   | Platform | Identity needed |
   |---|---|
   | Windows, MSIX | Package identity plus the COM activator declared in the manifest |
   | Windows, unpackaged | `AppNotificationManager.Register()`, or for the older API an AppUserModelID on a Start menu shortcut |
   | macOS | A code-signed app bundle. A bare executable crashes or is refused |
   | Linux | A `.desktop` file, with its name sent in the `desktop-entry` hint |

2. **Register the click handler before anything else in startup.** On Windows attach `NotificationInvoked`, then call `Register()`, then read `AppInstance.GetActivatedEventArgs()`; another order loses the click that launched the process. On macOS set the `UNUserNotificationCenter` delegate before `applicationDidFinishLaunching` returns.
3. **Encode the destination in the notification** as arguments or `userInfo`, such as an entity ID and an action. Do not rely on closures or in-memory objects, which are gone after a restart.
4. **Ask for permission in context.** macOS prompts once; after a refusal only System Settings can restore it. Show your own explanation first, and read the current settings at each launch.
5. **Decide foreground behaviour.** macOS suppresses banners for the frontmost app unless `willPresent` returns presentation options. Often in-app display is better, so choose explicitly.
6. **Replace instead of stacking.** Reuse the request identifier on macOS, tag and group on Windows, `replaces_id` on Linux. Remove a notification when its item is read elsewhere in the app.
7. **Query capabilities on Linux** with `GetCapabilities` before sending `actions` or markup. Servers differ, and unescaped `<` in a body can blank the message where `body-markup` is supported.

## Pitfalls

- **Elevated Windows processes cannot show app notifications.** `Show` fails without an error, which misleads anyone debugging from an administrator terminal.
- **Electron 42 moved macOS to `UNNotification`.** Unsigned development builds now emit `failed` instead of displaying. Ad-hoc or development signing is part of the test setup from that version on.
- **Notification object garbage-collected in Electron.** Keep a reference until `close`, and on Windows use `Notification.handleActivation` for clicks that arrive after a restart.
- **Focus rules.** On Windows a click may flash the taskbar instead of raising the window when activation is relayed between processes, because only some processes may take the foreground. Raise the window from the process that received the activation.
- **Privacy on the lock screen.** Previews can appear there. Offer a "hide content" setting for messages and financial data.
- **Remote image URLs** are not fetched for unpackaged Windows apps; download first and pass a local file.

## Verify

- Install the release artifact on a clean VM and send one notification of each type.
- Quit the app, click a notification from the notification centre, and arrive on the right screen.
- Revoke permission in system settings while the app runs. The settings page shows it and no feature waits on a callback.
- Turn on Do Not Disturb or Focus: critical information is still visible in the app.
- Send the same update five times: one entry remains.

## References

- [App notifications quickstart](https://learn.microsoft.com/en-us/windows/apps/develop/notifications/app-notifications/app-notifications-quickstart)
- [UNUserNotificationCenterDelegate](https://developer.apple.com/documentation/usernotifications/unusernotificationcenterdelegate)
- [Desktop Notifications specification](https://specifications.freedesktop.org/notification-spec/latest/)
- [Electron Notification](https://www.electronjs.org/docs/latest/api/notification)
