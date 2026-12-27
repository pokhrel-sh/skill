---
name: schedule-android-work-with-workmanager
description: Schedule deferrable, guaranteed Android work with WorkManager and diagnose why it did not run. Use when a Worker never starts, stops after ten minutes, runs twice, ignores its period, reports STOP_REASON_QUOTA, a dataSync foreground service hits its time limit, or someone wants an exact schedule. Not for iOS; see schedule-ios-background-tasks.
license: MIT
metadata:
  subcategory: android
  technologies: kotlin, android, workmanager
  stage: implement
  level: mid
  environment: android
  tools: adb, work-testing, android studio
  outputs: worker, unique work policy, stop reason logging
  related: schedule-ios-background-tasks, reduce-mobile-battery-drain, build-offline-first-mobile-sync, build-reliable-background-jobs, handle-android-process-death
  version: '1.0'
  provenance: original
---

# Schedule Android work with WorkManager

End state: each job has a unique name, explicit constraints, an idempotent worker and a recorded stop reason, and uses a different API where WorkManager is the wrong fit.

## Decisions

| Need | Use |
|---|---|
| Must finish eventually, survives reboot | WorkManager |
| Minutes-long transfer the user just requested | User-initiated data transfer job (API 34) |
| Fires at a wall-clock moment the user chose | `AlarmManager` exact alarm, with its permission |
| Only useful while the screen is open | Coroutine in `viewModelScope` |
| Ongoing and visible: navigation, workout, playback | Foreground service of the matching type |

## Workflow

1. **Always enqueue uniquely.** Plain `enqueue()` from `Application.onCreate` adds another copy at every start. Use `enqueueUniquePeriodicWork` with `UPDATE` when parameters may change, or `KEEP` when they do not.
2. **Set constraints that the work truly needs.** Each one is another reason not to run.
3. **Respect the floors.** Periodic work repeats at 15 minutes or more and may run anywhere inside its interval. Backoff starts at 30 seconds, exponential, and is capped at 5 hours.
4. **Keep inputs small.** `Data` is limited to 10 KB. Pass a row ID and load it in the worker.
5. **Make `doWork` idempotent and resumable.** A worker is stopped after about 10 minutes and when constraints drop, then restarted from the top.
6. **Use expedited work for short urgent jobs**, with `OutOfQuotaPolicy.RUN_AS_NON_EXPEDITED_WORK_REQUEST`. Below Android 12 it runs as a foreground service, so implement `getForegroundInfo()` or it throws.
7. **Log why it stopped:**

   ```kotlin
   class SyncWorker(ctx: Context, params: WorkerParameters) : CoroutineWorker(ctx, params) {
       override suspend fun doWork(): Result = try {
           sync(inputData.getLong("accountId", -1))
           Result.success()
       } catch (e: IOException) {
           if (runAttemptCount < 5) Result.retry() else Result.failure()
       }
   }
   ```

   Read `WorkInfo.stopReason` through `getWorkInfosForUniqueWorkFlow` and send it to telemetry.

## Pitfalls

- **Quota arrived for active apps in Android 16.** Approximate allowances are 20 minutes of regular jobs per hour in the active bucket and 10 minutes per 4 hours in working set. Running a foreground service at the same time no longer exempts jobs.
- **`dataSync` foreground services stop at 6 hours per day in the background** for apps targeting 35 or higher, and calling `setForeground` in a worker uses that budget.
- **Failure propagates.** `Result.failure()` fails every dependent request, and `APPEND` onto a failed chain fails at once. Use `APPEND_OR_REPLACE`.
- **Swiping the app away is harmless, force stop is not.** Force stop cancels jobs until the user opens the app. Some vendors treat a swipe as force stop.
- **Network constraint versus reality.** WorkManager before 2.11.2 had bugs where work ran while background network access was blocked. Upgrade before blaming the server.

## Verify

```bash
adb shell dumpsys jobscheduler | grep -A 30 "$APP_ID"
adb shell am broadcast -a androidx.work.diagnostics.REQUEST_DIAGNOSTICS -p "$APP_ID"
adb shell am set-standby-bucket "$APP_ID" rare
adb shell dumpsys deviceidle force-idle
```

- Use `WorkManagerTestInitHelper` with `TestDriver.setAllConstraintsMet` and `setPeriodDelayMet` in tests.
- Stop the worker mid-write, let it rerun, and compare rows for duplicates.
- Reboot the device and check the periodic entry is still listed once.

## References

- [Define work requests](https://developer.android.com/develop/background-work/background-tasks/persistent/getting-started/define-work)
- [Power management resource limits](https://developer.android.com/topic/performance/power/power-details)
- [Debug WorkManager](https://developer.android.com/develop/background-work/background-tasks/testing/persistent/debug)
