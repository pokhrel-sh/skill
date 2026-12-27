---
name: implement-reliable-push-notifications
description: Deliver push through APNs and FCM with correct registration, priority, token cleanup and measurement. Use when pushes arrive late or never, silent pushes stop working, BadDeviceToken or UNREGISTERED errors climb, high-priority FCM messages are deprioritized, or a signed-out user gets someone else's alerts. Not for choosing between email, SMS and push; see build-multichannel-notification-system.
license: MIT
metadata:
  subcategory: device
  technologies: apns, firebase cloud messaging, ios, android
  stage: implement
  level: senior
  environment: ios and android
  tools: firebase console, push notifications console, adb
  outputs: registration endpoint, sender with error handling, delivery funnel
  related: build-multichannel-notification-system, build-ios-widgets-and-live-activities, schedule-ios-background-tasks, reduce-mobile-battery-drain, deliver-outgoing-webhooks-reliably
  version: '1.0'
  provenance: original
---

# Implement reliable push notifications

End state: push is treated as a hint that can be lost. The app fetches the truth when opened, the server holds only live registrations, and each stage from send to open is counted.

## Workflow

1. **Upload registration on every launch and every change**, with user, install, platform, environment, app version and timestamp. FCM is moving from registration tokens to Firebase Installation IDs. New Android code implements `onRegistered()`; both forms are supported during the transition, so record which one you stored.
2. **Detach on sign-out**, on the server, before clearing local credentials. Otherwise the next user of the device receives private alerts.
3. **Request permission in context**, after an action that explains the benefit. On Android 13 and later and on iOS, a denial is hard to reverse. On Android, create channels first, because importance cannot be raised by code afterwards.
4. **Set delivery options explicitly:**

   | | APNs | FCM on Android |
   |---|---|---|
   | Visible and urgent | `apns-push-type: alert`, priority 10 | High priority; must produce a visible notification |
   | Background refresh | `background`, priority 5, only `content-available` in `aps` | Normal priority, waits for Doze windows |
   | Replaceable state | `apns-collapse-id`, up to 64 bytes | `collapse_key` |
   | Worthless when late | `apns-expiration: 0` or a real deadline | Short `ttl` |

5. **Handle responses by class.** APNs `410 Unregistered`: delete, unless the device re-registered after the returned timestamp. FCM `UNREGISTERED`: delete. `INVALID_ARGUMENT` means a dead registration only if the payload is valid; a template bug would otherwise wipe your table. Retry 5xx with backoff.
6. **Prune by age.** Treat a registration not refreshed for a month as stale. FCM expires Android ones after 270 days.
7. **Render from the payload.** In `onMessageReceived`, show the notification first and fetch extras in an expedited worker.
8. **Count the funnel**: attempted, accepted by the gateway, received (iOS service extension, Android handler), displayed, opened.

## Pitfalls

- **APNs stores one notification per app for an offline device.** Ten messages sent overnight arrive as one. Put a badge or summary in each.
- **Sandbox tokens sent to production** return `BadDeviceToken`. Xcode builds and store builds use different environments, so store it with the token.
- **High-priority FCM without a visible notification** is demoted for that install, based on the last 7 days. Compare `getPriority()` with `getOriginalPriority()` to detect it.
- **Regenerating the APNs provider JWT too often** returns `TooManyProviderTokenUpdates`. Reuse it for at least 20 minutes and at most an hour.
- **Silent push is not a scheduler.** iOS keeps only the newest pending one and discards it if the user force-quits the app.
- **Android force stop** blocks delivery until the next manual launch.
- **FCM proxying** lets Play services display notifications without starting your app, so handler-based counts fall. Use the aggregate delivery data as well.

## Verify

- With `adb shell dumpsys deviceidle force-idle`, send normal and high priority messages and record both arrival times.
- Test each state: foreground, background, swiped away, rebooted and locked, notifications disabled, Focus on.
- Sign out as A, sign in as B, and send to A. Nothing appears.
- Replay a captured 410 and a malformed payload in tests; only the first deletes a row.
- Alert on acceptance rate and on `UNREGISTERED` spikes per app version.

## References

- [Sending notification requests to APNs](https://developer.apple.com/documentation/usernotifications/sending-notification-requests-to-apns)
- [Pushing background updates to your app](https://developer.apple.com/documentation/usernotifications/pushing-background-updates-to-your-app)
- [Manage FCM registrations](https://firebase.google.com/docs/cloud-messaging/manage-tokens)
- [FCM message priority on Android](https://firebase.google.com/docs/cloud-messaging/android-message-priority)
