---
name: adopt-swift-strict-concurrency
description: Move a Swift target to complete concurrency checking and the Swift 6 language mode with deliberate isolation choices instead of scattered unchecked annotations. Use for "is not concurrency-safe because it is nonisolated global shared mutable state", "Sending risks causing data races", Sendable warnings by the hundred, or main-actor crashes after switching to Swift 6. Not for SwiftUI state design.
license: MIT
metadata:
  subcategory: apple
  technologies: swift, xcode, swiftpm
  stage: migrate
  level: senior
  environment: macos
  tools: swiftc, xcode, thread sanitizer
  outputs: per-target language mode, isolation decisions, list of audited unchecked types
  related: prevent-swift-retain-cycles, bridge-swift-and-objective-c, structure-swiftui-state-and-observation, fix-swiftui-performance-problems
  version: '1.0'
  provenance: original
---

# Adopt Swift strict concurrency

End state: each target compiles in Swift 6 mode, its default isolation is a recorded decision, and every `@unchecked Sendable` has a comment naming the lock that justifies it.

## Discover

- `swift --version`, plus the language mode of each target. The compiler version and the language mode are separate: a 6.x compiler in Swift 5 mode reports the same problems as warnings.
- Which targets are UI or app code, and which are libraries that others call from any thread.
- Closures passed to Objective-C or C callbacks. These cause the runtime crashes that no compiler message predicts.

## Decisions

| Target | Default isolation | Why |
|---|---|---|
| App, UI feature modules, scripts | `MainActor` | Most code is main-thread code already; many errors disappear |
| Networking, parsing, storage libraries | `nonisolated` | Callers choose where it runs |

Decide separately about `NonisolatedNonsendingByDefault` (Swift 6.2 and later). Without it, a `nonisolated async` function always leaves the caller's actor for the global executor. With it, the function stays on the caller's actor, and heavy work must opt out with `@concurrent`. Turning the flag on can therefore move CPU work onto the main thread silently.

```swift
// swift-tools-version: 6.2
.target(name: "Feature", swiftSettings: [
    .defaultIsolation(MainActor.self),
    .enableUpcomingFeature("NonisolatedNonsendingByDefault"),
])
```

In Xcode the equivalents are "Default Actor Isolation" and "Approachable Concurrency".

## Workflow

1. **Stay in Swift 5 mode and set checking to complete** (`-strict-concurrency=complete`) on one target. You get the full list as warnings, and the app still ships.
2. **Start with the target nobody imports**, usually the app. Its annotations cannot break other modules. Then work down to the shared ones.
3. **Fix globals first.** They are the largest group and mechanical: make it `let` with a `Sendable` type, annotate it with a global actor, or move it into an actor.
4. **Prefer value types over annotations.** A struct of `Sendable` members crosses boundaries free of charge. Convert a mutable class to an actor only if callers can tolerate `await`.
5. **Silence dependencies you do not own** with `@preconcurrency import Vendor`, and remove it once the vendor annotates its API. The compiler warns when it has become unnecessary.
6. **Switch the language mode to 6 for that target only**, then run it. New runtime isolation checks are active from this point.

## Pitfalls

- **Crash in `dispatch_assert_queue` after the switch.** A closure formed in `@MainActor` code and handed to an unannotated Objective-C API is assumed to be main-actor. If the framework calls it on a background queue, Swift 6 mode traps. Mark the closure `@Sendable` and hop explicitly.
- **Actors do not make sequences atomic.** At every `await` inside an actor method, other calls may interleave. Re-read state after the suspension, or store the in-flight `Task` and let later callers await it.
- **`nonisolated(unsafe)` and `@unchecked Sendable`** switch the check off and add no protection. Use them only with a real lock, such as `Mutex` from `Synchronization` (macOS 15, iOS 18) or `OSAllocatedUnfairLock`.
- **`Task.detached` to escape the main actor** drops priority and task-local values. `@concurrent` on the function says the same thing without that loss.
- **Protocol conformances on main-actor types.** Under default main-actor isolation the conformance itself is isolated, so passing the type to a nonisolated generic function fails with "main actor-isolated conformance cannot be used". Mark the witness, or the whole type, `nonisolated`.

## Verify

- Build with warnings as errors for finished targets so that they cannot regress.
- Run the test suite with Thread Sanitizer, since unchecked types are invisible to the compiler.
- Exercise each delegate and completion handler path in a Swift 6 build on a device: camera, location, notifications, URLSession.
- Use the Time Profiler to confirm that decoding and image work is not on the main thread after enabling the upcoming feature.

## References

- [Swift 6 concurrency migration guide](https://www.swift.org/migration/documentation/migrationguide/)
- [SE-0461: nonisolated async functions run on the caller's actor](https://github.com/swiftlang/swift-evolution/blob/main/proposals/0461-async-function-isolation.md)
- [SE-0466: control default actor isolation](https://github.com/swiftlang/swift-evolution/blob/main/proposals/0466-control-default-actor-isolation.md)
