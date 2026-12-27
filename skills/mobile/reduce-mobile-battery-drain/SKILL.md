---
name: reduce-mobile-battery-drain
description: Trace app battery use to wake locks, radio, location, CPU or GPU work and cut it with batching and system schedulers. Use when users see the app at the top of battery settings, Android vitals flags excessive partial wake locks, iOS reports energy exceptions, the phone runs warm, or background jobs run too often. Not for calculating embedded device runtime; see estimate-battery-life.
license: MIT
metadata:
  subcategory: quality
  technologies: ios, android
  stage: optimize
  level: senior
  environment: ios and android
  tools: power profiler, instruments, perfetto, battery historian
  outputs: energy attribution, reduced wakeups, field metric comparison
  related: track-location-with-low-battery-use, schedule-android-work-with-workmanager, schedule-ios-background-tasks, implement-reliable-push-notifications, estimate-battery-life
  version: '1.0'
  provenance: original
---

# Reduce mobile battery drain

End state: the drain is assigned to a component and a code path, background work runs in batches chosen by the system, and field metrics confirm the change.

## Discover

- Foreground or background? A warm phone in use suggests CPU, GPU or camera. Overnight drain suggests wake locks, alarms, location or network.
- Field data first: Android vitals wake-lock and wakeup pages, Xcode Organizer's Battery Usage pane, and MetricKit CPU exception reports. They name the affected versions.
- Google Play counts a session as excessive when partial wake locks total 2 hours or more in 24 hours, and flags the app when more than 5% of sessions over 28 days qualify (thresholds read in December 2026).

## Workflow

1. **Reproduce a quiet night.** Unplug, reset, leave the app in the background for several hours, then collect:

   ```bash
   adb shell dumpsys batterystats --reset
   # leave the device unplugged and idle, then reconnect
   adb bugreport overnight.zip
   adb shell dumpsys batterystats --charged "$APP_ID" | head -100
   ```

2. **Attribute.** Look for wake-lock tags and total time, alarm and job counts, mobile radio active time, and sensor or GPS time. On iOS use the Power Profiler instrument on an unplugged device.
3. **Wake locks.** Replace manual ones with WorkManager, or with the API made for the job (media, location, companion device). Where one must stay, use `acquire(timeoutMillis)` and release it in `finally`.
4. **Network.** Combine small requests and send them when the radio is already awake. The mobile radio stays in a high-power state for seconds after each transfer, so ten small uploads a minute apart cost far more than one.
5. **Polling.** Replace it with push plus a refresh on open.
6. **Periodic work.** Add constraints (`setRequiresCharging`, unmetered network) and lengthen intervals. Ask what breaks if it runs once a day.
7. **Foreground.** Stop animations, video and timers when not visible. Request 120 Hz only while something moves. Pause render loops when nothing changes.

## Pitfalls

- **The wake lock may belong to a library.** Tags starting with `*job*` come from JobScheduler jobs, usually WorkManager. A long one means your worker runs long, for example waiting on a request without a timeout.
- **Measuring on USB power.** Charging changes Doze, job constraints and statistics.
- **Exact alarms** wake the device from Doze. Use inexact ones unless the user set a time.
- **Requesting a battery-optimisation exemption** hides the problem and is restricted by Play policy.
- **Android standby buckets** already cap frequent work: about 10 minutes of job runtime per 12 hours in the frequent bucket. Work that needs more will simply be late.
- **iOS terminates heavy background CPU use.** A `cpu_resource` report is an early warning, even when users see no crash.
- **A pure black theme** helps only on OLED, and mostly at high brightness.

## Verify

- Repeat the same idle and active scripts on one device, with equal brightness, signal and starting charge. Do at least three runs, because noise is large.
- Compare wakeups, radio time and wake-lock time, which are steadier than percentage drained.
- Force Doze with `adb shell dumpsys deviceidle force-idle` and confirm features recover in the maintenance window.
- After release, wait for the 28-day vitals window to turn over before declaring success, and compare by app version.

## References

- [Excessive partial wake locks](https://developer.android.com/topic/performance/vitals/excessive-wakelock)
- [Power management restrictions by bucket](https://developer.android.com/topic/performance/power/power-details)
- [Doze and App Standby](https://developer.android.com/training/monitoring-device-state/doze-standby)
