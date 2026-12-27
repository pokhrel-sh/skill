---
name: reduce-mobile-app-startup-time
description: Measure and shorten cold start on iOS and Android by deferring initialisation, trimming libraries and shipping Baseline Profiles. Use when the splash screen lingers, Android vitals reports excessive cold starts, iOS kills launch with 0x8badf00d, startup regressed after adding an SDK, or the first screen appears but does not respond. Not for scroll or animation jank after launch.
license: MIT
metadata:
  subcategory: quality
  technologies: ios, android, swift, kotlin
  stage: optimize
  level: senior
  environment: ios and android
  tools: macrobenchmark, perfetto, instruments, xcode organizer
  outputs: startup breakdown, deferred initialisation plan, baseline profile, ci benchmark
  related: shrink-android-apps-with-r8, reduce-mobile-app-download-size, optimize-react-native-performance, fix-jetpack-compose-recomposition, symbolicate-and-triage-mobile-crashes
  version: '1.0'
  provenance: original
---

# Reduce mobile app startup time

End state: the time to a usable first screen is measured on a slow device, each remaining startup task has a reason, and CI catches regressions.

## Discover

- Define the end point. "First frame" can be an empty shell; "usable" is content the user can tap. Track both.
- Collect field percentiles by device class. Android vitals flags cold starts of 5 seconds or more, warm of 2 and hot of 1.5. Xcode Organizer shows iOS launch time per version.
- List everything that runs before the first frame, including work that libraries add without a call from you.

## Workflow

1. **Baseline on a physical low-end device**, release build:

   ```bash
   for i in 1 2 3 4 5 6 7 8 9 10; do
     adb shell am start -S -W -n "$APP_ID/$ACTIVITY" | grep TotalTime
   done
   ```

   On iOS use the App Launch template in Instruments, and `XCTApplicationLaunchMetric` in a UI test.
2. **Split the time**: process and library loading, application initialisation, first screen creation, data for that screen. Work on the largest part only.
3. **Sort every initialiser** into *needed for the first frame*, *soon after it*, or *on first use*. Crash reporting is usually the only SDK in the first group.
4. **Android.** Inspect the merged manifest for `ContentProvider` entries, which run before `Application.onCreate`. Move them to App Startup or remove them. Call `reportFullyDrawn()` when content is ready.
5. **Android compilation.** Generate a Baseline Profile covering launch and the first journey, and a Startup Profile for DEX layout. Google reports about 30% faster code execution from first launch for the former. The latter needs R8.
6. **iOS.** Reduce embedded dynamic frameworks with static linking or mergeable libraries (Xcode 15 and later). Remove `+load` methods and C++ static constructors, which run before `main`.
7. **Show cached content first**, then refresh. A launch that waits for the network has no upper bound.
8. **Set a budget** and run Macrobenchmark or the XCTest metric on a fixed device per merge.

## Pitfalls

- **Debug builds and emulators mislead.** Compose is especially slow in debug, and emulators do not represent flash storage speed.
- **Moving work to a background thread at launch** still competes for a few slow cores and for disk. Delay it until after the first frame instead.
- **Lazy singletons touched by the first screen** move the cost, not remove it. Check the trace after each change.
- **A Baseline Profile that is not installed** gives no gain. Sideloaded builds need `profileinstaller`; check with `adb shell dumpsys package dexopt`.
- **An extended splash screen** hides the time from the user's eyes and not from vitals.
- **iOS prewarming** may start the process before the user taps. Timing from process start then gives absurd values, so use MetricKit.
- **Migrations and remote configuration fetches** on the main thread cause the worst field cases and never show on a fresh test install.

## Verify

- Compare medians and the slowest decile over ten or more launches, same device and temperature.
- Test the launch after an update with a large existing database, and after a reboot.
- Benchmark with `CompilationMode.None()` and with the Baseline Profile to prove the profile is effective.
- Tap the first button as soon as it appears; it must respond.
- Watch field percentiles for two weeks per app version.

## References

- [App startup time on Android](https://developer.android.com/topic/performance/vitals/launch-time)
- [Baseline Profiles overview](https://developer.android.com/topic/performance/baselineprofiles/overview)
- [Reducing your app's launch time](https://developer.apple.com/documentation/xcode/reducing-your-app-s-launch-time)
