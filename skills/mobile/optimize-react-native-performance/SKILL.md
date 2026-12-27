---
name: optimize-react-native-performance
description: 'Find whether React Native slowness is on the JavaScript thread, the UI thread or at startup, then fix lists, renders, animations or bundle loading. Use when FlatList shows blank cells or "VirtualizedList: You have a large list that is slow to update", taps lag, navigation stutters, or the app is fast in development on iOS but slow on Android release. Not for web React; see eliminate-unnecessary-react-renders.'
license: MIT
metadata:
  subcategory: cross-platform
  technologies: react native, typescript, hermes
  stage: optimize
  level: mid
  environment: ios and android
  tools: react native devtools, perfetto, instruments
  outputs: release-build measurements, targeted fixes, regression check
  related: eliminate-unnecessary-react-renders, build-react-native-turbo-modules, upgrade-react-native-versions, reduce-mobile-app-startup-time, optimize-flutter-rendering-jank
  version: '1.0'
  provenance: original
---

# Optimize React Native performance

End state: the slow interaction is measured in a release build on a low-end Android phone, and the fix matches the thread that was busy.

## Discover

- Version and architecture. Since 0.82 only the New Architecture runs, and Hermes V1 is the default from 0.84. Advice about the bridge or `InteractionManager` tuning predates both.
- Is React Compiler enabled in the Babel config? If so, adding `memo` and `useCallback` by hand is mostly noise.
- Is `console.log` stripped from release bundles? Logging in a scroll handler alone can explain the lag.

## Workflow

1. **Build release**: `npx react-native run-android --mode release`. Development mode adds enough JavaScript cost to mislead every measurement.
2. **Find the busy thread** with the Perf Monitor in a development build as a hint, then confirm in a trace:
   - Taps ignored, scrolling still smooth: JavaScript thread blocked.
   - Scrolling itself stutters: UI thread, usually view count, shadows, or oversized images.
   - Slow only on launch: bundle evaluation and native initialisation.
3. **JavaScript thread.** Record the Performance panel in React Native DevTools. Split long tasks, mark non-urgent updates with `startTransition`, and move parsing or crypto into a native module.
4. **Lists.** Fix in this order:
   - Make rows cheap: fewer nested views, images requested at display size.
   - Give `getItemLayout` when heights are fixed.
   - Keep `renderItem` and `extraData` references stable.
   - Tune the window. `FlatList` defaults to `initialNumToRender` 10 and `windowSize` 21, meaning ten screens either side. A smaller window saves memory and *increases* blanking.
   - If rows vary and blanks persist, move to a recycling list such as FlashList and reset row-local state when the item changes.
5. **Animations.** Run them off the JavaScript thread with `useNativeDriver: true` or Reanimated worklets. From 0.89 the native driver also handles layout properties such as `height` and `margin`; earlier versions throw for them.
6. **Startup.** Lazy-load screens with `React.lazy` or inline `require`, and remove module-level side effects from the entry path.

## Decisions

| Symptom | Not the fix | Fix |
|---|---|---|
| Blank cells | `removeClippedSubviews`, which can lose content | Cheaper rows, then recycling |
| Whole feed re-renders on one like | A bigger `windowSize` | Per-item subscription or a selector |
| Header animation lags behind scroll | Throttling `onScroll` | Native-driven `Animated.event` or a worklet |

## Pitfalls

- **Context holding fast-changing values** re-renders every consumer. Split it, or use a store with selectors.
- **Recycled rows keep `useState` values** from the previous item. An expanded row reappears on unrelated content.
- **Full-size images in small frames** exhaust Android memory and look like a list problem.
- **Synchronous native methods** block the JavaScript thread for their whole duration.
- **Testing on a recent iPhone.** Its JavaScript speed hides problems that dominate on a budget Android device.

## Verify

- Record the same scripted scroll before and after in release, and compare dropped UI frames and the longest JavaScript task.
- Automate the flow with Maestro or Detox and capture `adb shell dumpsys gfxinfo $APP_ID` after it.
- Watch memory over a two-minute scroll; a windowing change should not trade jank for growth.
- Scroll fast by hand and look for blanks, wrong images in recycled rows and lost taps.

## References

- [Performance overview](https://reactnative.dev/docs/performance)
- [Optimizing FlatList configuration](https://reactnative.dev/docs/optimizing-flatlist-configuration)
- [FlashList](https://shopify.github.io/flash-list/)
