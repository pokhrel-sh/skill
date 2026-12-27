---
name: track-location-with-low-battery-use
description: Track device location on iOS and Android at the accuracy a feature needs without draining the battery. Use when a tracking app is blamed for battery use, background updates stop after minutes, Android delivers only a few fixes per hour, geofences fire late or vanish after reboot, or a store rejects background location. Not for server-side fence evaluation; see implement-geofencing-at-scale.
license: MIT
metadata:
  subcategory: device
  technologies: core location, fused location provider, ios, android
  stage: implement
  level: senior
  environment: ios and android
  tools: instruments, android studio, adb
  outputs: tracking mode table, permission flow, field test log
  related: reduce-mobile-battery-drain, implement-geofencing-at-scale, process-motion-sensor-data, schedule-android-work-with-workmanager, pass-app-store-review
  version: '1.0'
  provenance: original
---

# Track location with low battery use

End state: GPS runs only while the feature needs it, tracking survives backgrounding by the supported route, and gaps are visible in the data instead of guessed.

## Decisions

Choose the cheapest source that satisfies the requirement:

| Requirement | iOS | Android |
|---|---|---|
| Which city or area | Significant-change service | `PRIORITY_LOW_POWER` or passive |
| Arrived or left a place | `CLMonitor`, up to 20 conditions | Geofencing API, up to 100 per app |
| Rough trail, minutes apart | `CLLocationUpdate.liveUpdates()` | `PRIORITY_BALANCED_POWER_ACCURACY`, batched |
| Turn-by-turn or workout path | `liveUpdates` with a navigation or fitness configuration | `PRIORITY_HIGH_ACCURACY` in a foreground service |

## Workflow

1. **Write down the tolerated error and delay** in metres and seconds with the product owner. "Real time" usually turns out to be 30 seconds.
2. **Ask for permission in two steps.** When-in-use first, at the moment of use. Background access later, with an explanation. On Android 11 and later the background grant happens on a settings page, not in a dialog. Handle approximate-only location on both platforms.
3. **Android request.** Set a long interval and let the system batch:

   ```kotlin
   val request = LocationRequest.Builder(Priority.PRIORITY_BALANCED_POWER_ACCURACY, 60_000L)
       .setMinUpdateDistanceMeters(50f)
       .setMaxUpdateDelayMillis(300_000L)
       .build()
   ```

4. **Android continuous tracking.** Start a foreground service of type `location` while the app is visible, with `FOREGROUND_SERVICE_LOCATION`. It can then continue with only when-in-use permission. A background app without it gets a few fixes per hour.
5. **iOS background.** Enable the Location updates mode, hold a `CLBackgroundActivitySession` started in the foreground, and hold a `CLServiceSession`. Recreate both immediately when the system relaunches the app.
6. **Stop when still.** `liveUpdates` pauses itself and reports `stationary`. On Android drop to a geofence around the last point, or use activity transitions, and resume on exit.
7. **Upload in batches** with the original timestamp and accuracy. A radio wake per point can cost more than the fix itself.

## Pitfalls

- **Geofences are cleared by an Android reboot.** Register them again on boot. Use a radius of at least 100 to 150 metres and expect alerts minutes late.
- **The first fix is often cached.** Check its age and `horizontalAccuracy` before drawing or billing from it. A negative accuracy on iOS means invalid.
- **Filtering only by accuracy** passes confident urban-canyon errors. Also reject implied speeds that are impossible.
- **Vendor battery managers** stop even foreground services on some phones. Detect silence on the server and tell the user, rather than hiding the gap.
- **Location in both a web view and native code** doubles the session.
- **Store policy.** Google Play requires a declaration and a prominent disclosure for background location, and Apple expects the purpose string to describe the feature. Remove the background permission if step 4 covers you.

## Verify

- Drive or walk a known route with the phone locked in a pocket. Compare distance, longest gap and error against a reference track.
- Run a four-hour battery comparison on the same device with tracking off, on, and stationary.
- Use `adb shell dumpsys location` to see which app holds which request, and confirm nothing remains after tracking stops.
- Revoke permission, switch to approximate, and reboot during a session.

## References

- [Handling location updates in the background](https://developer.apple.com/documentation/corelocation/handling-location-updates-in-the-background)
- [CLMonitor](https://developer.apple.com/documentation/corelocation/clmonitor)
- [Android location and battery life](https://developer.android.com/develop/sensors-and-location/location/battery)
- [Android geofencing](https://developer.android.com/develop/sensors-and-location/location/geofencing)
