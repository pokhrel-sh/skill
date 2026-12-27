---
name: share-logic-with-kotlin-multiplatform
description: Share business logic between Android and iOS with Kotlin Multiplatform, including module boundaries, Swift-facing API and framework delivery. Use when evaluating KMP, when Swift sees awkward names or cannot cancel suspend calls, when a Kotlin exception kills the iOS app, or when duplicate Kotlin runtimes or linker errors appear. Not for shared UI frameworks or coroutine basics; see structure-kotlin-coroutines-and-flows.
license: MIT
metadata:
  subcategory: cross-platform
  technologies: kotlin, kotlin multiplatform, swift
  stage: design
  level: senior
  environment: ios and android
  tools: gradle, xcode, android studio
  outputs: shared module, swift api review, ci artifact
  related: structure-kotlin-coroutines-and-flows, migrate-android-room-databases, build-offline-first-mobile-sync, adopt-swift-strict-concurrency, bridge-swift-and-objective-c
  version: '1.0'
  provenance: original
---

# Share logic with Kotlin Multiplatform

End state: rules that must agree on both platforms live in one tested module, the Swift API reads naturally, and the iOS team can build without deep Gradle knowledge.

## Decisions

**What to share.** Good first candidates are validation, pricing rules, sync engines, API clients and parsers. Leave out UI, permissions, notifications and anything that mostly wraps a platform API. If the candidate module is mainly platform calls, sharing adds a layer and removes none.

**How Swift sees it:**

| | Objective-C interop | Swift export |
|---|---|---|
| Status, December 2026 | Stable default | Beta, needs Kotlin 2.5 |
| Minimum iOS | Any supported target | 18.0 |
| `suspend` and `Flow` | Completion handlers; `Flow` needs a wrapper or SKIE | `async` and `AsyncSequence` |
| Overloads, nullable primitives | Mangled names, `KotlinInt?` boxes | Native Swift |
| Callable from Objective-C | Yes | No |

Never link both forms into one Xcode target, since that embeds two Kotlin runtimes.

## Workflow

1. Start with one module that has no platform dependency and good tests. Move its tests to `commonTest` first.
2. Inject platform behaviour through interfaces. Reserve `expect`/`actual` for small factories and primitives; interfaces can be faked, `actual` declarations cannot.
3. Expose a small facade for iOS. Mark everything else `internal`, because each public declaration enlarges the framework and its header.
4. Produce **one** umbrella framework per app. Two Kotlin frameworks each carry their own runtime and standard library, so the same class from each is a different type.
5. Annotate throwing functions:

   ```kotlin
   class OrderApi internal constructor(private val repo: OrderRepository) {
       @Throws(OrderException::class, CancellationException::class)
       suspend fun submit(order: Order): Receipt = repo.submit(order)
   }
   ```

6. Choose delivery: direct Xcode integration in a monorepo, or a versioned XCFramework through SwiftPM when iOS lives in another repository. The second lets iOS developers work without a JDK.
7. Review the generated Swift interface in pull requests as you would any public API.

## Pitfalls

- **An undeclared Kotlin exception terminates the iOS process.** Swift cannot catch it. Prefer returning sealed results across the boundary.
- **Cancelling a Swift `Task` does not cancel the coroutine** with plain Objective-C interop. Return a handle with `cancel()`, or use SKIE or Swift export.
- **Sealed classes and enums lose exhaustiveness** in Swift through the Objective-C header. Every `switch` needs a `default`, which then hides new cases.
- **Generics on interfaces and top-level functions are erased.** Wrap collections in named classes where the type matters.
- **Main-thread assumptions.** Callbacks may arrive on any thread. Say which dispatcher the facade uses, and hop to the main actor in Swift.
- **Debug frameworks are far slower and larger** than release ones. Measure performance and size with release.
- **Android-only libraries in `commonMain`** are found late. Check for iOS artifacts before choosing a dependency.

## Verify

- Run `./gradlew allTests` on macOS CI so tests also execute on the iOS simulator target. JVM-only runs miss native differences.
- Write a small Swift test that calls each facade method, cancels one, and triggers one declared exception.
- Record app size with and without the framework, and the clean and incremental Xcode build times.
- Hold a review after the first shipped module: were platform fixes in shared code made by both teams?

## References

- [Interoperability with Swift using Swift export](https://kotlinlang.org/docs/native-swift-export.html)
- [Interoperability with Swift and Objective-C](https://kotlinlang.org/docs/native-objc-interop.html)
- [Expected and actual declarations](https://kotlinlang.org/docs/multiplatform/multiplatform-expect-actual.html)
