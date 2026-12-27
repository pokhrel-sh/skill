---
name: schedule-ios-background-tasks
description: Choose and implement BGAppRefreshTask, BGProcessingTask, BGContinuedProcessingTask, background URLSession or silent push so iOS work finishes when the app is not in front. Use when a background task never runs, submit fails with BGTaskSchedulerErrorDomain code 1, 2 or 3, an export dies after backgrounding, or refresh works in the debugger but not for users. Not for Android; see schedule-android-work-with-workmanager.
license: MIT
metadata:
  subcategory: ios
  technologies: swift, backgroundtasks, urlsession
  stage: implement
  level: senior
  environment: ios
  tools: xcode, lldb, console
  outputs: registered task handlers, scheduling policy, expiration handling
  related: build-offline-first-mobile-sync, implement-reliable-push-notifications, reduce-mobile-battery-drain, schedule-android-work-with-workmanager
  version: '1.0'
  provenance: original
---

# Schedule iOS background tasks

End state: each piece of work uses the mechanism built for it, survives early termination, and has a foreground fallback, because iOS never guarantees that a scheduled task runs.

## Decisions

| Work | Mechanism | Limits to design for |
|---|---|---|
| Finish a short save on exit | `beginBackgroundTask` | Seconds; check `backgroundTimeRemaining` |
| Refresh a feed before the next visit | `BGAppRefreshTask` | About 30 seconds; frequency follows app usage |
| Database cleanup, model training | `BGProcessingTask` | Minutes, usually idle and charging overnight |
| Export or upload the user just started | `BGContinuedProcessingTask` (iOS 26) | Must start from a tap; shows progress; the user can cancel |
| Large upload or download | Background `URLSession` | Runs outside your process |
| Server-side change hint | Silent push | Best effort, coalesced, 30 seconds |

## Workflow

1. Add the Background Modes capability and list every identifier in `BGTaskSchedulerPermittedIdentifiers`.
2. **Register handlers before `didFinishLaunching` returns.** Registering lazily from a screen crashes or misses the launch, since the system starts the app without UI.
3. Submit when the app enters the background. Submitting again with the same identifier replaces the pending request, which pushes `earliestBeginDate` later each time. Check `pendingTaskRequests()` first if users open the app often.
4. In the handler, schedule the next occurrence first, then set `expirationHandler`, then start cancellable work in small committed units.

   ```swift
   BGTaskScheduler.shared.register(
       forTaskWithIdentifier: "com.example.app.refresh", using: nil
   ) { task in
       scheduleNextRefresh()
       let work = Task {
           let ok = await SyncEngine.shared.runOnce()
           task.setTaskCompleted(success: ok)
       }
       task.expirationHandler = { work.cancel() }
   }
   ```

5. For continued processing, update `task.progress` steadily. Tasks reporting minimal progress are stopped first under resource pressure. Request `.gpu` only if `BGTaskScheduler.supportedResources` contains it.
6. Run the same sync on foreground entry whenever the last success is older than your freshness target.

## Pitfalls

- **Force quitting from the app switcher stops scheduled launches** until the user opens the app again, and running continued tasks are cancelled without a callback.
- **Code 1 (`unavailable`) in the Simulator is expected**; on a device it usually means Background App Refresh is off. Code 3 (`notPermitted`) is a missing identifier or mode, and code 2 is too many pending requests.
- **Missing `setTaskCompleted` on one path** gets the app killed at expiry and lowers its future priority.
- **Locked-device file access.** Files with complete protection are unreadable overnight. Use `completeUntilFirstUserAuthentication` for anything the task touches, including Keychain items.
- **Low Power Mode** suspends refresh. Treat it as normal, not as an error.

## Verify

- On a device, pause after submission and force a launch, then an expiry:

  ```text
  e -l objc -- (void)[[BGTaskScheduler sharedScheduler] _simulateLaunchForTaskWithIdentifier:@"TASK_ID"]
  e -l objc -- (void)[[BGTaskScheduler sharedScheduler] _simulateExpirationForTaskWithIdentifier:@"TASK_ID"]
  ```

- Expire mid-write and confirm the next run resumes without duplicates.
- Record submit, start, finish and expiry with timestamps, and upload them. The ratio of started to submitted by device is the real delivery rate.
- Leave a locked TestFlight device charging overnight and read the log in the morning.

## References

- [BGTaskScheduler](https://developer.apple.com/documentation/backgroundtasks/bgtaskscheduler)
- [Performing long-running tasks on iOS and iPadOS](https://developer.apple.com/documentation/backgroundtasks/performing-long-running-tasks-on-ios-and-ipados)
- [Downloading files in the background](https://developer.apple.com/documentation/foundation/downloading-files-in-the-background)
