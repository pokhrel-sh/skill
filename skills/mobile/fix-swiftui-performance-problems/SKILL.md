---
name: fix-swiftui-performance-problems
description: Find and remove SwiftUI hitches by tracing long view bodies and excess updates with the SwiftUI instrument, then narrowing dependencies and moving work out of body. Use when a List stutters, typing lags, scrolling drops frames, a body runs hundreds of times, or Instruments shows orange and red Long View Body Updates. Not for choosing where state lives; see structure-swiftui-state-and-observation.
license: MIT
metadata:
  subcategory: ios
  technologies: swift, swiftui, instruments
  stage: optimize
  level: senior
  environment: ios
  tools: instruments, xcode organizer
  outputs: before and after traces, narrowed dependencies, scroll performance test
  related: structure-swiftui-state-and-observation, mix-uikit-and-swiftui, reduce-mobile-app-startup-time, symbolicate-and-triage-mobile-crashes
  version: '1.0'
  provenance: original
---

# Fix SwiftUI performance problems

End state: the named interaction runs without hitches on the oldest supported device, shown by two traces of the same gesture.

## Workflow

1. **Record on a device with a Release build** (Product > Profile, SwiftUI template). Simulator timings use the Mac's CPU and hide the problem. Script the gesture so both traces match.
2. **Classify before editing.** The SwiftUI track separates two causes with opposite fixes:
   - *Long View Body Updates*: orange above 500 microseconds, red above 1000. One body is expensive.
   - *Many short updates* in Update Groups with no red. Too many views depend on something that changes often.
3. **For a long body**, set the inspection range to that update and open Time Profiler with "Show Calls Made by `YourView.body`". A single occurrence rarely has enough samples, so repeat the gesture and aggregate. Typical finds are formatter construction, sorting or filtering, image decoding and `AttributedString` parsing. Compute them when the data changes and store the result.
4. **For excess updates**, find which value each view reads and shrink it:
   - Split a view so the fast-changing read (scroll offset, timer, text) sits in the smallest leaf.
   - Pass a row its own fields rather than the whole store. With `@Observable`, reading `store.items` in a row subscribes that row to every insertion.
   - Keep geometry and scroll offsets out of `@Environment`; each write makes every reader of that key re-check.
5. **Repair list identity.** Use a stable model ID in `ForEach`. `id: \.self` on a mutable struct, or `UUID()` created in a computed property, rebuilds every row on each refresh.
6. **Re-record** the scripted gesture and compare hitch time and update counts.

## Decisions

| Symptom in the trace | First change to try |
|---|---|
| Red body, CPU inside your code | Precompute in the model, off the main actor if it takes milliseconds |
| Red body, CPU in text or geometry layout | Flatten nested stacks; drop `GeometryReader` around list rows |
| Hundreds of short updates per keystroke | Move the text field's state into its own subview |
| Long Platform View Updates lane | The hosted UIKit view is slow; profile its `updateUIView` |
| Hitch with quiet SwiftUI lanes | Rendering cost such as blur, shadow or masks, or main-thread I/O elsewhere |

## Pitfalls

- **`AnyView` in rows and conditional row counts.** `List` must resolve how many views each element yields. A `ForEach` body that sometimes returns nothing forces it to visit all elements; filter the collection first.
- **`LazyVStack` never recycles the way `List` does.** Memory grows with distance scrolled, which reads as a leak on long feeds.
- **`_printChanges()` left in a build** adds its own cost. It explains *why* a view updated, never how long it took.
- **`.equatable()` or `Equatable` views** compare inputs on each pass. With large value types the comparison can cost more than the body.
- **`drawingGroup()`** rasterises offscreen: useful for many overlapping shapes, harmful for text and for views containing controls.
- **Debug builds** exaggerate body cost heavily. Never set a budget from one.

## Verify

- Trace the original gesture on the same device and OS. Report hitch time and the count of red updates before and after.
- Add a UI performance test using `XCTOSSignpostMetric.scrollingAndDecelerationMetric` with a stored baseline for the affected screen.
- After release, watch Hitches in Xcode Organizer for the new version, filtered to the slowest device class.

## References

- [Understanding and improving SwiftUI performance](https://developer.apple.com/documentation/xcode/understanding-and-improving-swiftui-performance)
- [Improving app responsiveness](https://developer.apple.com/documentation/xcode/improving-app-responsiveness)
