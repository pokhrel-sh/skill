---
name: build-react-native-turbo-modules
description: Write a typed React Native Turbo Native Module with Codegen for Kotlin and Objective-C++ or Swift. Use when you see "TurboModuleRegistry.getEnforcing(...) could not be found", need a platform SDK in JavaScript, are converting a NativeModules bridge module after 0.82, or Codegen produces no spec class. Not for Flutter; see write-flutter-platform-channels.
license: MIT
metadata:
  subcategory: cross-platform
  technologies: react native, typescript, kotlin, swift
  stage: implement
  level: senior
  environment: ios and android
  tools: codegen, xcode, android studio
  outputs: codegen spec, android and ios implementations, js wrapper and mock
  related: write-flutter-platform-channels, optimize-react-native-performance, upgrade-react-native-versions, bridge-swift-and-objective-c
  version: '1.0'
  provenance: original
---

# Build React Native Turbo Modules

End state: one TypeScript spec generates both native interfaces, the build fails if native code drifts from it, and JavaScript uses a small wrapper with a mock.

## Discover

- `react-native` version. 0.82 and later run only the New Architecture. 0.89 removed more legacy iOS and Android classes, so old template code may not compile.
- Whether an Expo project would be better served by the Expo Modules API, which needs less native glue.
- Whether an existing maintained library already wraps the SDK.

## Workflow

1. **Write the spec** in a file whose name starts with `Native`. Codegen ignores other names without a warning.

   ```typescript
   import type {CodegenTypes, TurboModule} from 'react-native';
   import {TurboModuleRegistry} from 'react-native';

   export interface Spec extends TurboModule {
     connect(deviceId: string): Promise<string>;
     lastReading(): number | null;
     readonly onReading: CodegenTypes.EventEmitter<{value: number}>;
   }

   export default TurboModuleRegistry.getEnforcing<Spec>('NativeMeter');
   ```

2. **Register it** in `package.json`. The iOS map links the JavaScript name to your class:

   ```json
   {
     "codegenConfig": {
       "name": "MeterSpec",
       "type": "modules",
       "jsSrcsDir": "specs",
       "android": {"javaPackageName": "com.example.meter"},
       "ios": {"modulesProvider": {"NativeMeter": "RCTNativeMeter"}}
     }
   }
   ```

3. **Generate before coding**: `./gradlew generateCodegenArtifactsFromSchema` in `android`, and `bundle exec pod install` in `ios` (or `npx react-native spm update` in a SwiftPM project). Then implement the generated class so the compiler checks you.
4. **Android**: extend `NativeMeterSpec`, return the name from `getName()`, and expose it through a `BaseReactPackage` with a `ReactModuleInfo` that marks it as a Turbo Module.
5. **iOS**: the registered class is Objective-C++ (`.mm`) because `getTurboModule:` returns a C++ type. Keep it thin and forward to a Swift class.
6. **Choose sync or async per method.** A non-Promise return value blocks the JavaScript thread. Reserve it for reads from memory that take microseconds.
7. **Release resources** in `invalidate()`. It runs on reload, where leaked listeners otherwise double.

## Pitfalls

- **`getEnforcing` throws at import time**, taking down the screen that imports it. Use `get` and a fallback for modules that exist on one platform only.
- **Renaming in one place.** The registry string, `getName()`, `moduleName` and the `modulesProvider` key must match exactly.
- **`number` is a double.** 64-bit IDs lose precision above 2^53, so send them as strings.
- **Untyped `Object` parameters** disable most of the checking. Use object literal types.
- **Assuming the main thread.** Methods are not called there by default. Dispatch UI work yourself.
- **A Promise neither resolved nor rejected** leaves the JavaScript caller waiting forever. SDK delegates often have a third outcome such as cancelled.
- **Android activity access.** `currentActivity` can be null during startup and after backgrounding.

## Verify

- Change a type in the spec and rebuild without touching native code. Both platforms must fail to compile.
- Reload JavaScript ten times and confirm each event arrives once.
- Run a release build with R8 enabled; reflection problems only show there.
- Mock the wrapper in Jest, and cover the native side with one end-to-end test per platform.
- Time synchronous methods on a slow device and convert any above a millisecond to Promises.

## References

- [Turbo Native Modules introduction](https://reactnative.dev/docs/turbo-native-modules-introduction)
- [Emitting events from native modules](https://reactnative.dev/docs/the-new-architecture/native-modules-custom-events)
- [What is Codegen](https://reactnative.dev/docs/the-new-architecture/what-is-codegen)
