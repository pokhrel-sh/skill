---
name: write-flutter-platform-channels
description: Call native iOS and Android APIs from Flutter with Pigeon, MethodChannel, EventChannel or FFI, with correct threading, errors and lifecycle. Use when you see MissingPluginException, "Reply already submitted", "Methods marked with @UiThread must be executed on the main thread", Integer cannot be cast to Long, or a native SDK freezes the Flutter UI. Not for React Native; see build-react-native-turbo-modules.
license: MIT
metadata:
  subcategory: cross-platform
  technologies: dart, flutter, kotlin, swift
  stage: implement
  level: senior
  environment: ios and android
  tools: pigeon, android studio, xcode
  outputs: typed channel contract, native handlers, dart wrapper with fake
  related: build-react-native-turbo-modules, optimize-flutter-rendering-jank, structure-dart-isolates-and-async, bridge-swift-and-objective-c
  version: '1.0'
  provenance: original
---

# Write Flutter platform channels

End state: a typed contract is generated on both sides, each call replies exactly once, slow native work leaves the main thread, and Dart code depends on an interface that tests can fake.

## Decisions

| Situation | Choose |
|---|---|
| Your own calls to Kotlin or Swift | Pigeon, which generates typed code for both directions |
| Native emits a stream: sensors, player events | `EventChannel`, or Pigeon event channel APIs |
| C library, or high-frequency numeric calls | `dart:ffi` with FFIgen |
| Direct use of an existing Java or Kotlin API | JNIgen |
| One trivial call in one app | `MethodChannel` by hand |

## Workflow

1. **Search pub.dev first**, and check that the plugin is maintained and supports `UIScene`.
2. **Define the contract in Dart** and generate:

   ```dart
   import 'package:pigeon/pigeon.dart';

   class ScanResult {
     ScanResult({required this.code, required this.timestampMs});
     final String code;
     final int timestampMs;
   }

   @HostApi()
   abstract class ScannerApi {
     @async
     ScanResult scan(int timeoutMs);
     void cancel();
   }
   ```

3. **Mark anything that waits as `@async`** and complete its callback once on every path, including cancel and timeout.
4. **Move heavy work off the main thread.** On current Flutter for Android and iOS, Dart UI code runs on the platform thread, so a blocking handler stops frames. Use a coroutine dispatcher or `makeBackgroundTaskQueue()` on Android and a dispatch queue on iOS, then post the reply correctly.
5. **Map failures to stable error codes** and convert `PlatformException` into your own Dart exceptions in one wrapper class.
6. **Follow the lifecycle.** On Android implement `ActivityAware` and drop the activity in `onDetachedFromActivity`. On iOS receive URL and foreground events through scene callbacks, because apps built with Xcode 27 must use `UIScene`.
7. **Close streams.** `onCancel` in the stream handler must unregister the native listener.

## Pitfalls

- **`MissingPluginException` after adding native code** usually means a hot restart. Native changes need a full rebuild. In release-only cases suspect R8 removing the plugin class.
- **`Reply already submitted`** comes from an SDK that calls its callback more than once, or from success followed by a catch block. Guard with a flag, or resume a continuation once.
- **Integers change type.** The standard codec sends a Dart `int` as `Int` when it fits 32 bits and `Long` when it does not, so a cast that works for small IDs crashes for timestamps. Read as `Number`, or use Pigeon, which always generates `Long`.
- **Calling Dart from a native background thread** crashes. Switch to the main thread first.
- **Channels in a spawned isolate** need `BackgroundIsolateBinaryMessenger.ensureInitialized(rootToken)`, and cannot receive calls initiated by native code.
- **Large byte buffers are copied** at each crossing. Pass a file path, texture ID or FFI pointer for video and images.
- **Several Flutter engines** each attach the plugin. Static singletons in native code then answer the wrong engine.

## Verify

- Test Dart logic against a fake implementation of the wrapper, and the wire contract with an integration test on each platform.
- Call the slow method while an animation runs in profile mode; the animation stays smooth.
- Trigger every error path: permission denied, SDK absent, timeout, cancel, and activity recreated midway.
- Send a value above 2147483647 and one that is null.
- Build a release variant with shrinking on and repeat one call.

## References

- [Platform channels](https://docs.flutter.dev/platform-integration/platform-channels)
- [Pigeon](https://pub.dev/packages/pigeon)
- [UIScene migration for Flutter](https://docs.flutter.dev/release/breaking-changes/uiscenedelegate)
