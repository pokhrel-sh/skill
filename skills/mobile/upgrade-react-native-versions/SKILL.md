---
name: upgrade-react-native-versions
description: Upgrade a React Native or Expo app across versions using template diffs, a library compatibility pass and stepwise releases. Use when an upgrade fails in pod install or Gradle, native files conflict with the Upgrade Helper, a library breaks on the New Architecture, or the app is several versions behind support. Not for general package bumps; see upgrade-major-dependency-versions.
license: MIT
metadata:
  subcategory: cross-platform
  technologies: react native, expo, gradle, cocoapods
  stage: migrate
  level: senior
  environment: ios and android
  tools: upgrade helper, npm, xcode, gradle
  outputs: version path, native project diff, library compatibility table, rollout plan
  related: upgrade-major-dependency-versions, build-react-native-turbo-modules, optimize-react-native-performance, resolve-dependency-version-conflicts, symbolicate-and-triage-mobile-crashes
  version: '1.0'
  provenance: original
---

# Upgrade React Native versions

End state: the app runs on a supported version, native projects match the template apart from documented changes, and the release can be halted by crash rate.

## Discover

- As of December 2026 the latest release is 0.89. Only the last three minor series are maintained, and a new one ships about every two months, so a version is supported for roughly half a year.
- List dependencies with native code: anything containing an `ios`, `android` or `codegenConfig` entry. They decide the schedule, not your JavaScript.
- Find local changes to `ios/`, `android/`, `metro.config.js` and `babel.config.js` with `git log`, and any `patches/` directory.

## Decisions

- **Expo:** move one SDK at a time with `npx expo install --fix` and `npx expo-doctor`. SDK 59 carries 0.89.
- **Bare app, up to three minors behind:** go straight to the target.
- **Bare app, further behind:** stop at the versions that changed the ground rules, and ship each stop:

  | Stop | Why |
  |---|---|
  | 0.81 or earlier | Last releases where the Legacy Architecture can still run. Enable the New Architecture here, where you can switch back |
  | 0.82 to 0.83 | New Architecture only |
  | 0.84 to 0.85 | Hermes V1 default, Node.js 22, Jest preset moved to its own package |
  | 0.87 | Android Gradle Plugin 9, Kotlin 2 minimum, strict TypeScript API |
  | 0.89 | SwiftPM for new projects, more legacy classes removed, `targetSdk` 37 |

## Workflow

1. Get a green baseline: both platforms build in release, and a short end-to-end suite passes.
2. Update native libraries to versions that support both the current and the target release, one pull request each, while still on the old version. This removes most of the risk before the jump.
3. Open the Upgrade Helper for the exact pair of versions and apply the diff by hand to native files. For heavily drifted projects, generate a fresh app at the target version and move your changes into it.
4. Change `react-native`, `react` and every `@react-native/*` package together to matching versions.
5. Clean once, thoroughly:

   ```bash
   rm -rf node_modules ios/Pods ios/build android/build android/app/build android/.gradle
   npm ci
   (cd ios && bundle exec pod install)
   npx react-native start --reset-cache
   ```

6. Fix compile errors, then types, then behaviour. Test keyboard, safe areas and back handling by eye, because raising `targetSdk` changes them.
7. Leave optional moves such as SwiftPM adoption for a separate release. Existing apps stay on CocoaPods until you run `react-native spm add --deintegrate`.

## Pitfalls

- **Mixing toolchain and framework changes.** A new Xcode plus a new React Native gives errors nobody can attribute.
- **`patch-package` patches applied to a new version** may succeed by accident and break logic. Review each one.
- **Custom Metro config** copied from an old template misses new defaults. Extend `@react-native/metro-config` with `mergeConfig` instead of replacing it.
- **`contentContainerStyle` padding on iOS in 0.89** acts as a minimum at safe-area edges, so list spacing can shift.
- **Over-the-air updates across native versions** crash old binaries. Bind updates to a runtime version.

## Verify

- Compare app size, cold start and memory with the previous store build on the same devices.
- Install the store version, sign in, then update over it. Storage libraries sometimes change formats.
- Crash deliberately in JavaScript and native code, and confirm both symbolicate.
- Roll out to a small share first and hold if the crash-free rate falls below the previous release.

## Rollback

A store release cannot be withdrawn from devices. Keep the old branch buildable, halt the staged rollout, and submit the previous code with a higher build number. Avoid irreversible local data migrations in this release.

## References

- [Upgrading to new versions](https://reactnative.dev/docs/upgrading)
- [Upgrade Helper](https://react-native-community.github.io/upgrade-helper/)
- [Releases and support status](https://reactnative.dev/releases/overview)
