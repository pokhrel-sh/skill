---
name: process-motion-sensor-data
description: Read accelerometer, gyroscope and fused attitude data on iOS and Android and turn it into stable gestures, orientation or activity signals. Use when readings are noisy, axes are swapped after rotation, iOS and Android give opposite signs, SecurityException mentions HIGH_SAMPLING_RATE_SENSORS, or sampling stops in the background. Not for designing filters mathematically; see design-digital-filters.
license: MIT
metadata:
  subcategory: device
  technologies: core motion, android sensors, swift, kotlin
  stage: implement
  level: mid
  environment: ios and android
  tools: android studio, xcode, python
  outputs: normalized sensor stream, detector, recorded test fixtures
  related: design-digital-filters, implement-extended-kalman-filters, track-location-with-low-battery-use, reduce-mobile-battery-drain
  version: '1.0'
  provenance: original
---

# Process motion sensor data

End state: both platforms feed one normalised stream with real timestamps, and the detector is tuned and tested against recordings rather than by waving a phone.

## Decisions

Use the highest-level source that answers the question. Each level down costs battery and calibration work.

| Question | iOS | Android |
|---|---|---|
| Steps, or walking versus driving | `CMPedometer`, `CMMotionActivityManager` | Step counter, Activity Recognition |
| Which way is the device pointing | `CMDeviceMotion.attitude` | `TYPE_GAME_ROTATION_VECTOR`, no magnetometer drift; `TYPE_ROTATION_VECTOR` for true heading |
| Shake, tap, jerk without gravity | `userAcceleration` | `TYPE_LINEAR_ACCELERATION` |
| Your own fusion or research capture | Raw streams | Raw, uncalibrated sensors |

## Workflow

1. **Normalise at the boundary.** iOS reports acceleration in g, Android in m/s². The signs are opposite: a phone lying face up reads about -1 on z on iOS and +9.81 on Android. Multiply iOS values by -9.81 to match Android.
2. **Use sensor timestamps, not arrival time.** Delivery is bursty. Android's `event.timestamp` is in nanoseconds since boot; iOS uses seconds since boot. Compute the interval between samples for every integration step.
3. **Ask for the rate you need.** 50 Hz covers gestures and tilt. On Android 12 and later, more than 200 Hz requires the `HIGH_SAMPLING_RATE_SENSORS` permission, and requested delays are hints, so measure the real rate.
4. **Remap for screen rotation.** Sensor axes follow the device's natural orientation, not the screen. Use `SensorManager.remapCoordinateSystem` with the display rotation. On some tablets natural is landscape.
5. **Filter for the purpose.** Low-pass for tilt, high-pass or gravity-free input for shakes. Then add hysteresis: enter above one threshold, leave below a lower one, with a refractory time after each trigger.
6. **Record labelled sessions** of real gestures and of ordinary handling (pocket, stairs, car, table). Tune against false triggers per hour, not only detection rate.
7. **Batch and stop.** Pass `maxReportLatencyUs` for logging so the processor can sleep, and unregister in `onPause`. On iOS share one `CMMotionManager` for the app; several instances reduce the achievable rate.

## Pitfalls

- **Integrating acceleration twice for position** drifts by metres within seconds. Consumer sensors cannot do indoor positioning this way.
- **Euler angles jump near vertical.** Keep quaternions or rotation matrices internally, and derive angles only for display.
- **Magnetic heading near cars, laptops and magnetic cases** is wrong by tens of degrees. Check the reported accuracy, and avoid the magnetometer if relative rotation is enough.
- **Android background apps** receive no events from continuous sensors. Recording needs a foreground service, and a wake-up sensor or wake lock when the screen is off.
- **`NSMotionUsageDescription` missing** crashes on first use of activity or pedometer data.
- **Heart rate permissions changed.** For apps targeting API 36, body sensors use the granular health permissions instead of `BODY_SENSORS`.
- **Handlers on the main queue** at 100 Hz cause dropped frames. Use a dedicated queue.

## Verify

- Put a phone still on a table: magnitude is 9.81 within a few percent, and rotation is near zero on both platforms after normalisation.
- Replay the same recording through the Kotlin and Swift detectors and compare event times.
- Run all recordings in CI and fail when detections or false triggers regress.
- Test left hand, upside down, and in each screen orientation.
- Confirm with `adb shell dumpsys sensorservice` that no listener remains after leaving the screen.

## References

- [CMMotionManager](https://developer.apple.com/documentation/coremotion/cmmotionmanager)
- [Android sensors overview](https://developer.android.com/develop/sensors-and-location/sensors/sensors_overview)
- [Android motion sensors](https://developer.android.com/develop/sensors-and-location/sensors/sensors_motion)
