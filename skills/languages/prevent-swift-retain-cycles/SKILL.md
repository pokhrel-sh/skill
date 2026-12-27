---
name: prevent-swift-retain-cycles
description: Find and break Swift reference cycles and abandoned objects in closures, tasks, timers, delegates and sessions, and guard against them in tests. Use when deinit never prints, view controllers or view models pile up after dismissal, memory grows with navigation, or the Memory Graph shows a purple warning. Not for data races or actor errors.
license: MIT
metadata:
  subcategory: apple
  technologies: swift, objective-c, xcode
  stage: debug
  level: mid
  environment: macos
  tools: xcode memory graph, leaks, instruments
  outputs: identified cycle, ownership fix, deallocation test
  related: adopt-swift-strict-concurrency, bridge-swift-and-objective-c, structure-swiftui-state-and-observation, profile-heap-growth
  version: '1.0'
  provenance: original
---

# Prevent Swift retain cycles

End state: closing a feature deallocates its objects within a known time, and a test fails when one of them survives.

## Workflow

1. **Establish which object survives.** Open and close the screen three times, then use Debug Memory Graph in Xcode and filter by your module name. Three instances of the view model confirm it. Turn on Malloc Stack Logging in the scheme so that each node shows where it was allocated.
2. **Separate a cycle from an abandoned object.** They need different fixes, and only one is detected automatically.

   | Finding | Meaning |
   |---|---|
   | `leaks` or the graph marks it | Closed cycle that nothing reachable refers to |
   | Alive, but `leaks` reports 0 | A live root still holds it: run loop timer, notification centre, session, running task, singleton |

3. **Follow the incoming references** from the surviving object until you find the one that should have been weak or should have been cancelled.
4. **Fix at the owner**, using the table below, and then add the test.

   | Holder | What it does | Release |
   |---|---|---|
   | Stored closure using `self` | Cycle | `[weak self]` |
   | Delegate property | Cycle if strong | `weak var`, with the protocol constrained to `AnyObject` |
   | `Timer.scheduledTimer(target:)` | Run loop keeps the timer, timer keeps the target | `invalidate()`, or the block form with weak self |
   | `NotificationCenter` block observer | Centre keeps the block until removal | keep the token and remove it |
   | `URLSession` with a delegate | Session keeps the delegate **strongly** | `finishTasksAndInvalidate()` |
   | Stored `Task` with a loop | Task keeps `self` until the loop ends | cancel, and weak self as below |

5. **Handle long-running tasks properly.** `Task { }` captures `self` strongly without requiring you to write `self.`, so nothing in the source hints at it. Moving `guard let self` to the top does not help: the strong reference lives until the loop ends.

   ```swift
   task = Task { [weak self] in
       while !Task.isCancelled {
           guard let self else { return }   // re-acquired on each pass
           await self.poll()
           try? await Task.sleep(for: .seconds(5))
       }
   }
   ```

   Here `self` survives at most one sleep after the owner lets go. For prompt release, narrow the scope with `do { guard let self else { return }; await self.poll() }` so that the sleep holds nothing.
6. **Cancel from an event, not from `deinit`.** If the task retains the object, `deinit` can never run to cancel it. Use `.task` in SwiftUI, `viewDidDisappear`, or an explicit `stop()`.

## Pitfalls

- **An inner `[weak self]` does not weaken the outer closure.** In `a { b { [weak self] in … } }`, the outer closure captures `self` strongly to form the weak reference. Put the capture list on the outermost escaping closure.
- **`for await` over notifications or a stream never finishes.** The task and everything it captured live for ever unless cancelled. It does not appear as a cycle.
- **`unowned` as a faster `weak`.** It traps when a callback arrives after deallocation, which is precisely what happens on slow networks. Reserve it for children that cannot outlive their parent.
- **Weak self everywhere.** Non-escaping closures (`map`, `forEach`) and one-shot animations do not cycle. Blanket weak capture also hides bugs where the work should have completed, such as a save that is skipped after dismissal.
- **Method references**: `button.onTap = handleTap` captures `self` strongly with no closure in sight.
- **Lazy closures and Combine**: `assign(to:on: self)` stored in `self` is a cycle. `assign(to: &$published)` is not.

## Verify

- Unit test: create the object in a `do` scope, trigger the callback or start the task, leave the scope, then assert that a `weak` reference is `nil`. For tasks, allow one loop interval before asserting.
- For a command-line target or test binary, `leaks --atExit -- ./app` returns a non-zero status when it finds leaks, so CI can use it.
- In Instruments, use Allocations with "Mark Generation" after each open and close. Persistent growth per generation should be near zero for your own types.

## References

- [Automatic Reference Counting](https://docs.swift.org/swift-book/documentation/the-swift-programming-language/automaticreferencecounting/)
- [Gathering information about memory use](https://developer.apple.com/documentation/xcode/gathering-information-about-memory-use)
- [URLSession: delegate ownership](https://developer.apple.com/documentation/foundation/urlsession/init(configuration:delegate:delegatequeue:))
