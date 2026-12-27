---
name: optimize-flutter-rendering-jank
description: Diagnose dropped frames in Flutter by separating UI-thread from raster-thread cost and fixing the matching cause. Use when scrolling or transitions stutter, DevTools shows red frames, "Skipped frames" appears in logcat, an animation is slow only the first time, or a plugin call freezes the interface. Not for picking a state library; see structure-flutter-state-management.
license: MIT
metadata:
  subcategory: cross-platform
  technologies: dart, flutter, impeller
  stage: optimize
  level: mid
  environment: ios and android
  tools: flutter devtools, flutter cli
  outputs: profile-mode timeline, targeted fix, frame timing test
  related: structure-flutter-state-management, write-flutter-platform-channels, structure-dart-isolates-and-async, reduce-mobile-app-startup-time
  version: '1.0'
  provenance: original
---

# Optimize Flutter rendering jank

End state: the affected interaction stays inside the frame budget in profile mode on the slowest supported phone. The budget is 16.7 ms at 60 Hz and 8.3 ms at 120 Hz, for each thread separately.

## Workflow

1. **Run `flutter run --profile` on a physical device.** Debug mode is unoptimised and simulators do not support profile mode. No conclusion from debug is valid.
2. **Open the Performance view in DevTools** and click a janky frame. Two bars decide everything that follows:
   - *UI bar long*: Dart work, meaning build, layout or your own code.
   - *Raster bar long*: the scene is expensive to draw, although Dart was quick.
3. **UI-bound.** Turn on "Track widget builds" and record again.
   - Move `setState` or the state subscription down to the widget that changes.
   - Give `AnimatedBuilder` and `ListenableBuilder` a `child` so the static part is not rebuilt each tick.
   - Use `const` constructors. An identical widget instance stops the rebuild there.
   - Use `ListView.builder` with `itemExtent` or `prototypeItem`. `shrinkWrap: true` inside another scroll view builds every child at once.
   - Move JSON parsing and sorting to `Isolate.run`.
4. **Raster-bound.** Look for `saveLayer` events in the timeline.
   - Replace `Opacity` around large subtrees with a colour that has alpha, or `FadeTransition` for animation.
   - Prefer `borderRadius` in a `BoxDecoration` to `ClipRRect`, and avoid `Clip.antiAliasWithSaveLayer`.
   - Limit `BackdropFilter`; its cost follows the blurred area. Never place one in each list row.
   - Decode images at display size with `cacheWidth` or `ResizeImage`. A 4000-pixel photo in a 100-pixel avatar costs decode time and texture memory.
5. **Add `RepaintBoundary` only with evidence.** Enable `debugRepaintRainbowEnabled`. If a static region changes colour along with a small animation, isolate the animation.

## Decisions

| Observation | Meaning |
|---|---|
| Both bars short, still visibly uneven | Platform-thread stall or uneven frame pacing; capture a system trace |
| Jank only during plugin calls | UI and platform threads are merged on Android and iOS, so a slow synchronous native handler now blocks Dart |
| Jank only on the first run of an effect | Check that Impeller is active. Shader compilation jank belongs to the old Skia path |
| Worse on old Android only | Below API 29 or without Vulkan, Impeller falls back to OpenGL |

## Pitfalls

- **`IntrinsicHeight` and `IntrinsicWidth` in list items** can make layout cost grow quadratically with depth.
- **`addPostFrameCallback` that calls `setState`** produces a second frame each time and can loop unnoticed.
- **`--no-enable-impeller` as a fix.** iOS has no alternative renderer, and the opt-out is being removed elsewhere. Use it to confirm a renderer bug, then file the bug.
- **Wrapping everything in `RepaintBoundary`** spends GPU memory on layers and can slow the raster thread.

## Verify

- Write an integration test with `traceAction` and `TimelineSummary`, run it with `flutter drive --profile`, and compare the 90th and 99th percentile build and raster times.
- Repeat on a 120 Hz device, where a 10 ms frame that passed before now drops.
- Look at the screen after replacing effects; blur and clipping changes alter the design.
- In production, sample `SchedulerBinding.instance.addTimingsCallback` and report the share of slow frames by device model.

## References

- [Flutter performance profiling](https://docs.flutter.dev/perf/ui-performance)
- [Performance best practices](https://docs.flutter.dev/perf/best-practices)
- [Impeller rendering engine](https://docs.flutter.dev/perf/impeller)
