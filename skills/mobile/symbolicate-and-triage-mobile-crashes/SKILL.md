---
name: symbolicate-and-triage-mobile-crashes
description: Turn iOS and Android crash, ANR and native reports into readable stacks and rank them by user impact. Use when a report shows hex addresses or names like a.b.c, "missing dSYM" appears in a dashboard, Play vitals and Crashlytics disagree, the app vanishes without any crash report, or a rollout must be stopped or continued. Not for reading core dumps; see debug-native-crashes-from-core-dumps.
license: MIT
metadata:
  subcategory: quality
  technologies: ios, android, crashlytics, metrickit
  stage: debug
  level: mid
  environment: ios and android
  tools: atos, retrace, ndk-stack, play console, xcode organizer
  outputs: symbolicated stacks, ranked issue list, release decision, symbol upload step
  related: debug-native-crashes-from-core-dumps, shrink-android-apps-with-r8, define-release-validation-gates, prevent-swift-retain-cycles, reduce-mobile-app-startup-time
  version: '1.0'
  provenance: original
---

# Symbolicate and triage mobile crashes

End state: every release archives matching symbols automatically, each top issue has a readable stack and an owner, and stopping a rollout follows an agreed number.

## Discover

Identify the kind of termination first, because each has its own evidence:

| Kind | Where to look |
|---|---|
| Swift or Objective-C crash | Exception type and the triggered thread |
| Watchdog, `0x8badf00d` | Main thread stack at launch or resume |
| Killed for memory | No crash log; iOS Jetsam reports or MetricKit, Android `ApplicationExitInfo` |
| ANR | Main thread *and* whoever holds the lock it waits for |
| Android native | Tombstone with signal and build IDs |

## Workflow

1. **iOS.** Match the binary UUID, then resolve using the load address in the report:

   ```bash
   dwarfdump --uuid App.app.dSYM
   atos -arch arm64 -i -o App.app.dSYM/Contents/Resources/DWARF/App -l "$LOAD_ADDRESS" "$ADDRESS"
   ```

2. **Android Java and Kotlin.** `retrace mapping.txt stacktrace.txt`, with the mapping from the same build.
3. **Android native.** `ndk-stack -sym "$SYMBOLS_DIR" -dump tombstone.txt`, using unstripped libraries.
4. **Flutter and React Native** add a layer: `flutter symbolize` with the split debug info, and `metro-symbolicate` with the Hermes source map.
5. **Automate.** Upload dSYMs, `mapping.txt`, native symbols and source maps in the same CI job that builds the release, and fail it if an upload fails. Keep copies for as long as any user runs that version.
6. **Rank** by affected users, then by journey (payment before settings), then by whether it is new in this version. Group by the first frame that belongs to you, not by the exception name.
7. **Look at the shared conditions**: OS version, device model, free memory, foreground or background, time since launch. A crash limited to one phone model points to a driver or vendor change.
8. **Decide.** Play's bad-behaviour thresholds, read December 2026: 1.09% of daily users with a user-perceived crash and 0.47% with an ANR overall, or 8% on a single phone model. Set your own halt value well below them.

## Pitfalls

- **Rebuilding the same commit gives a different UUID.** Its dSYM will not match. Only the archived one works.
- **Dashboards measure different things.** Play counts daily active users and includes crashes before your SDK starts. Crashlytics reports by session or by user, and misses early and system kills.
- **The top frame is often innocent.** `abort`, `objc_msgSend` or `swift_release` show where the damage was noticed. Look for earlier misuse, and run Address or Thread Sanitizer.
- **An ANR stack is a snapshot.** An idle main thread (`nativePollOnce`) means the blockage had already ended. Use groups and traces.
- **Memory kills on Android 17** can show `REASON_OTHER` with a `MemoryLimiter` description. A dashboard limited to crashes hides them.
- **Percentages at 1% rollout** swing on a handful of users. Set a minimum sample before acting.
- **Catching the exception** to silence the top issue moves the failure to a later, stranger place.

## Verify

- Ship a hidden test crash per layer (Swift or Kotlin, native, JavaScript or Dart) in the internal build, and read each symbolicated.
- Record `getHistoricalProcessExitReasons` on Android startup, and subscribe to MetricKit diagnostics on iOS.
- After a fix, confirm that the issue disappears *in the new version*, not merely that the total falls.
- Test the rollout halt procedure once before it is needed.

## References

- [Adding identifiable symbol names to a crash report](https://developer.apple.com/documentation/xcode/adding-identifiable-symbol-names-to-a-crash-report)
- [Android vitals](https://developer.android.com/topic/performance/vitals)
- [retrace](https://developer.android.com/tools/retrace)
- [ApplicationExitInfo](https://developer.android.com/reference/android/app/ApplicationExitInfo)
