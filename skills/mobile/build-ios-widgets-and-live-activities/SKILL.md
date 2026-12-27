---
name: build-ios-widgets-and-live-activities
description: Build WidgetKit widgets and ActivityKit Live Activities that stay current inside system refresh budgets, share data with the app and update by push. Use when a widget stops refreshing, shows a blank or redacted placeholder, reports "Please adopt containerBackground API", or a Live Activity goes stale, fails to start, or ignores pushes. Not for ordinary alert delivery; see implement-reliable-push-notifications.
license: MIT
metadata:
  subcategory: ios
  technologies: swift, widgetkit, activitykit, apns
  stage: implement
  level: mid
  environment: ios
  tools: xcode, push notifications console
  outputs: widget extension, live activity, push update path
  related: implement-reliable-push-notifications, schedule-ios-background-tasks, structure-swiftui-state-and-observation, manage-ios-code-signing
  version: '1.0'
  provenance: original
---

# Build iOS widgets and Live Activities

End state: the widget shows the correct entry from a precomputed timeline without spending its reload budget, and each Live Activity has a server that can update and end it.

## Decisions

| Need | Mechanism |
|---|---|
| Glanceable data that changes on a known schedule | Timeline with future entries |
| Data that changes unpredictably, tolerable delay | WidgetKit push, or `reloadTimelines` when the app learns of a change |
| One event with a start and an end, under 8 hours | Live Activity |
| Same event for a large audience | Live Activity on a broadcast channel (iOS 18) |
| Clock, countdown or elapsed time | `Text(date, style: .timer)`, which needs no reload |

## Workflow

1. **Share data through an App Group.** The extension is a separate process with its own container. Write a small snapshot from the app, then call `WidgetCenter.shared.reloadTimelines(ofKind:)`.
2. **Precompute entries.** A frequently viewed widget typically gets 40 to 70 reloads a day, roughly every 15 to 60 minutes. Ten entries cost one reload. Reloads while the app is foreground, or caused by an App Intent button, are not charged.
3. **Downsample images to the rendered size** before putting them in an entry. An oversized image fails archiving and the widget stays blank, with the reason only in the extension's log.
4. **Wrap the view in `containerBackground(for: .widget)`** (iOS 17) so the system can remove the background in StandBy and tinted modes.
5. **Start the Live Activity from the foreground**, or remotely with a push-to-start token (iOS 17.2). Keep attributes plus state within 4 KB combined.
6. **Observe `pushTokenUpdates` for the life of the activity.** The token is not ready when `request` returns and can rotate later. Upload every value and retire the old one.
7. **Push updates** with topic `BUNDLE_ID.push-type.liveactivity`, `apns-push-type: liveactivity`, and a `timestamp` in `aps`. Use priority 5 for routine changes and 10 for those a person must see now.
8. **Set `stale-date`** and render a visible stale state. Always send an `end` event with final content.

## Pitfalls

- **An older `timestamp` is ignored without an error.** Skewed server clocks look like lost pushes.
- **`content-state` must decode into your `ContentState` exactly.** Dates use the default `Codable` strategy, so an ISO 8601 string silently fails.
- **The view has no network access.** `AsyncImage` never loads. Ship assets in the bundle or write files to the App Group first.
- **After 8 hours the system ends the activity** and drops it from the Dynamic Island, though it may stay on the Lock Screen up to 4 more hours.
- **Height above 160 points is truncated.** On narrow Dynamic Island layouts check `isDynamicIslandLimitedInWidth`.
- **Budgets are relaxed when debugging from Xcode**, so refresh behaviour there proves nothing about a real day.

## Verify

- Run a TestFlight build for two days and log each `getTimeline` call. Compare with the expected count.
- Send updates from Apple's Push Notifications Console: normal, oversized, wrong `timestamp`, and `end`.
- Kill the app, then update the activity by push alone.
- Snapshot every family in light, dark, tinted, StandBy and the largest text size.

## References

- [Keeping a widget up to date](https://developer.apple.com/documentation/widgetkit/keeping-a-widget-up-to-date)
- [Displaying live data with Live Activities](https://developer.apple.com/documentation/activitykit/displaying-live-data-with-live-activities)
- [Updating Live Activities with push notifications](https://developer.apple.com/documentation/activitykit/starting-and-updating-live-activities-with-activitykit-push-notifications)
