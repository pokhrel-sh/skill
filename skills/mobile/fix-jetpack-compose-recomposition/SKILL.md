---
name: fix-jetpack-compose-recomposition
description: Trace and fix excess Jetpack Compose recomposition using release builds, compiler reports and deferred state reads. Use when a LazyColumn janks, Layout Inspector counts climb during scroll or animation, a composable is marked unstable, or someone suggests adding @Stable or ImmutableList everywhere. Not for screen state architecture; see structure-android-architecture-with-viewmodels.
license: MIT
metadata:
  subcategory: android
  technologies: kotlin, jetpack compose, android
  stage: optimize
  level: senior
  environment: android
  tools: layout inspector, macrobenchmark, perfetto
  outputs: frame timing baseline, targeted fixes, benchmark
  related: structure-android-architecture-with-viewmodels, structure-kotlin-coroutines-and-flows, reduce-mobile-app-startup-time, shrink-android-apps-with-r8
  version: '1.0'
  provenance: original
---

# Fix Jetpack Compose recomposition

End state: frame timing on a mid-range device meets target for the affected gesture. A low recomposition count is a means, not the goal, because skipping also costs comparisons.

## Discover

- Kotlin version. From 2.0.20, strong skipping is on by default: every restartable composable is skippable, unstable parameters compare by `===`, stable ones by `equals()`, and lambdas are remembered automatically. Much older advice about unstable lambdas no longer applies.
- Compose runtime version. `computedStateOf` needs 1.13.
- Whether anyone has measured a release build. Debug Compose is slow enough to invent problems.

## Workflow

1. **Benchmark first** with Macrobenchmark `FrameTimingMetric` on a physical device, release variant with R8 on and `CompilationMode.Partial()`.
2. **Locate the composable** in Layout Inspector. High recompositions *and* high skips means a parent reads fast state. High recompositions with no skips means a parameter is a new instance each time.
3. **Generate compiler reports** only for the suspect module and read `MODULE-composables.txt`:

   ```kotlin
   composeCompiler {
       reportsDestination = layout.buildDirectory.dir("compose_compiler")
       metricsDestination = layout.buildDirectory.dir("compose_compiler")
   }
   ```

4. **Defer the read.** Pass `() -> Float` instead of `Float` for scroll or animation values and use the lambda modifiers: `Modifier.offset { }`, `graphicsLayer { }`, `drawBehind { }`. The read then moves to layout or draw, and composition does not run.
5. **Dampen fast state** where the UI needs only a threshold. On 1.13 and later use `remember { computedStateOf { state.firstVisibleItemIndex > 0 } }`. Use `derivedStateOf` on older versions, or when the calculation is expensive and read several times.
6. **Fix lazy lists**: a stable, unique, Bundle-saveable `key`, plus `contentType` when rows differ in shape.
7. **Stop upstream churn.** A repository that rebuilds an equal `List` on every emission defeats `===`. Add `distinctUntilChanged()` or keep the old instance.

## Decisions

| Class | Action |
|---|---|
| Scalars only, from a non-Compose module, often re-created with equal values | `@Immutable`, or list it in the stability configuration file |
| Holds a large `List` | Leave it unstable. Marking it stable makes Compose call `equals()` on every element |
| Truly mutable without snapshot state | Neither annotation; fix the model |

## Pitfalls

- **Backwards writes.** Changing state already read in the same composition loops every frame. Layout Inspector shows a count rising while the screen is idle.
- **`remember(listState.firstVisibleItemIndex) { derivedStateOf { ... } }`** recreates the derived object on each change and removes the benefit.
- **`@Stable` is a promise, not a request.** A wrong annotation gives stale UI that is much harder to find than jank.
- **Animating `Modifier.padding` or `size`** runs layout for the subtree each frame. Prefer `graphicsLayer` when siblings need not move.
- **Reading `items.size` through derived state** adds bookkeeping without saving work.

## Verify

- Re-run the benchmark and compare `frameOverrunMs` at P90 and P99. Keep the change only if frames improve.
- Capture a Perfetto trace with `androidx.compose.runtime:runtime-tracing` and confirm the composable no longer appears during the gesture.
- Test a content update by hand: edit an item and confirm its row changes. That catches false stability promises.

## References

- [Diagnose stability issues](https://developer.android.com/develop/ui/compose/performance/stability/diagnose)
- [Strong skipping mode](https://developer.android.com/develop/ui/compose/performance/stability/strongskipping)
- [Compose performance best practices](https://developer.android.com/develop/ui/compose/performance/bestpractices)
