---
name: reduce-mobile-app-download-size
description: Cut iOS and Android download and install size using thinning reports, bundle analysis, asset work and on-demand delivery. Use when the app passes 200 MB, Play warns about mobile data, App Store Connect lists a large device variant, size jumped after a dependency, or a universal APK looks twice as big as expected. Not for R8 keep-rule failures; see shrink-android-apps-with-r8.
license: MIT
metadata:
  subcategory: quality
  technologies: ios, android, app bundle
  stage: optimize
  level: mid
  environment: ios and android
  tools: bundletool, apk analyzer, xcodebuild
  outputs: size breakdown per device, reductions, ci size budget
  related: shrink-android-apps-with-r8, compress-images-without-visible-loss, reduce-mobile-app-startup-time, optimize-flutter-rendering-jank
  version: '1.0'
  provenance: original
---

# Reduce mobile app download size

End state: the team tracks what a real device downloads, the largest causes are removed or delivered later, and pull requests show their size effect.

## Discover

Measure the right number. An `.ipa`, `.xcarchive`, `.app`, `.aab` or universal APK contains content for many devices and is not what users receive.

- **iOS**: export the archive with `thinning` set to `<thin-for-all-variants>` in the export options, then read `App Thinning Size Report.txt`. The compressed value is the download, the uncompressed value is the installed size. TestFlight builds are larger than store builds.
- **Android**:

  ```bash
  bundletool build-apks --bundle=app-release.aab --output=app.apks
  bundletool get-size total --apks=app.apks --dimensions=ABI,SCREEN_DENSITY
  ```

- **Play limits, read December 2026** (compressed): 500 MB for the base module, 500 MB for each feature module, 1.5 GB per asset pack. Users on mobile data see a warning above 200 MB.

## Workflow

1. Break one device variant down by category: executable code, native libraries, images, fonts, media, machine learning models, web or JavaScript bundles.
2. **Unused content first.** Look for sample media, duplicated fonts, old onboarding videos, resources inside SDKs, and languages you do not support (`localeFilters` on Android).
3. **Images.** Put iOS images in asset catalogs so thinning can drop other scales; loose files in the bundle are never thinned. Use WebP or AVIF on Android and HEIC or vectors on iOS.
4. **Code.** Enable R8 with resource shrinking on Android. On iOS, use dead-code stripping, build with `-Osize` where speed is not critical, and check that debug symbols are not in the shipped binary.
5. **SDKs.** Build with and without each large one. The difference often decides the discussion, and there may be a smaller variant without unused features.
6. **Deliver later** what few users need: Play Asset Delivery or feature modules, and Background Assets on iOS. On-Demand Resources is deprecated as of iOS 27.
7. **Set a budget in CI** on the thinned or per-device size and comment the change on each pull request.

## Pitfalls

- **Compressing native libraries in the APK** reduces the file and increases installed size, because they are extracted. Keep them uncompressed and page-aligned; Play compresses the download anyway.
- **Shipping `x86_64` libraries** affects the bundle but not ARM users. Removing them saves nothing for customers and blocks emulators and some Chromebooks.
- **Swift generics and large enums** can multiply code. A link map shows which modules grew.
- **Moving essentials to a later download** makes the first launch depend on the network. Provide a fallback and progress.
- **Update size differs from download size.** Many small changed files patch better than one archive that changes entirely.
- **App Clips have their own limits**, up to 100 MB on iOS 17 and later for digital invocations only, and lower for physical ones.

## Verify

- Compare the same device variant before and after, both compressed and installed.
- Open every screen that uses a removed or recompressed asset on low- and high-density devices.
- Install through a Play internal track and TestFlight, with on-demand content requested offline, on slow data, and with full storage.
- Add a 5 MB file in a test branch and confirm that CI fails.

## References

- [Reducing your app's size](https://developer.apple.com/documentation/xcode/reducing-your-app-s-size)
- [App Store maximum build file sizes](https://developer.apple.com/help/app-store-connect/reference/app-uploads/maximum-build-file-sizes/)
- [bundletool](https://developer.android.com/tools/bundletool)
- [Play Asset Delivery](https://developer.android.com/guide/playcore/asset-delivery)
