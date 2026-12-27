---
name: structure-kotlin-coroutines-and-flows
description: Structure Kotlin coroutine scopes, cancellation and Flow sharing so work neither leaks nor disappears. Use when a failing child cancels unrelated work, exceptions vanish in async or launch, cancellation is swallowed by runCatching, StateFlow drops events, stateIn keeps upstream running, or runTest hangs. Not for JVM thread migration; see adopt-java-virtual-threads.
license: MIT
metadata:
  subcategory: jvm
  technologies: kotlin, kotlinx-coroutines, android
  stage: design
  level: mid
  environment: any
  tools: kotlinx-coroutines-test
  outputs: scope ownership map, corrected flow sharing, coroutine tests
  related: adopt-java-virtual-threads, share-logic-with-kotlin-multiplatform, design-go-context-cancellation, structure-dart-isolates-and-async
  version: '1.0'
  provenance: original
---

# Structure Kotlin coroutines and flows

End state: every coroutine belongs to a scope with a clear end, failures propagate only as far as intended, and each hot flow has a stated replay and stop policy.

## Workflow

1. **Assign scopes by lifetime.** Screen work goes in `viewModelScope`, request work in the request's scope, process-wide work in one injected application scope with `SupervisorJob()` and an exception handler. `GlobalScope` and ad hoc `CoroutineScope(Dispatchers.IO)` fields have no owner.
2. **Make functions suspend by default.** A class launching internally on a scope it created hides failures from callers. Launch at the edge.
3. **Choose failure semantics per group.** `coroutineScope` is all-or-nothing. `supervisorScope` lets siblings survive, and then each child handles its own error.
4. **Move the dispatcher decision to the callee.** A repository function wraps blocking calls in `withContext(ioDispatcher)` with the dispatcher injected, so callers may run on the main thread and tests can replace it.
5. **Pick the stream type from what loss means.**

   | Need | Use |
   |---|---|
   | Latest state, duplicates irrelevant | `StateFlow` (conflated, compares with `equals`) |
   | Event for one consumer, must not be lost while nobody collects | `Channel(BUFFERED).receiveAsFlow()`, or model it as state that the UI acknowledges |
   | Broadcast to present subscribers | `SharedFlow` with explicit `extraBufferCapacity` |
   | Wrapping a callback API | `callbackFlow` ending with `awaitClose { unregister() }` |

6. **Share upstream work** with `stateIn(scope, SharingStarted.WhileSubscribed(5_000), initial)`. The five-second grace survives an Android configuration change. `Eagerly` and `Lazily` never stop until the scope ends.

## Pitfalls

- **`runCatching` and `catch (e: Exception)` swallow `CancellationException`.** The coroutine then continues after cancellation. Rethrow it, or call `coroutineContext.ensureActive()` first in the catch block.
- **`withTimeout` throws a subclass of `CancellationException`.** Uncaught inside `launch`, it ends that coroutine silently, with no crash and no log. Use `withTimeoutOrNull` or convert it to a domain error.
- **`launch(SupervisorJob())` breaks the parent link.** The child no longer stops with the scope, and its own children still cancel each other. Use `supervisorScope`.
- **`try { async { ... } } catch`** does not isolate failure. Inside a regular scope the child cancels the parent as soon as it fails, before `await` is reached.
- **`flowOn` affects only operators above it**; `withContext` around `emit` throws "Flow invariant is violated".
- **Mutating a list inside a `StateFlow` value** emits nothing, because the reference compares equal. Assign a new immutable copy with `update { }`, which is also atomic.
- **`MutableSharedFlow()` with default arguments** has no buffer and no replay. `tryEmit` then returns false whenever a subscriber exists, and events sent without one are discarded.
- **Cleanup that suspends in `finally`** fails immediately after cancellation. Wrap it in `withContext(NonCancellable)`, and keep it short.
- **CPU loops ignore cancellation** without a suspension point; add `ensureActive()` or `yield()`.

## Verify

- Use `runTest` with `StandardTestDispatcher(testScheduler)` injected everywhere. A real `Dispatchers.IO` inside escapes virtual time and causes flaky or hanging tests.
- Collect hot flows in `backgroundScope`, or `runTest` waits for them and times out.
- Test that cancelling the scope during a request leaves no active children: `scope.coroutineContext.job.children.none()`.
- Force one of two parallel calls to fail, and assert whether the other survived, matching the decision from step 3.

## References

- [Coroutine exceptions handling](https://kotlinlang.org/docs/exception-handling.html)
- [Cancellation and timeouts](https://kotlinlang.org/docs/cancellation-and-timeouts.html)
- [Kotlin Flow](https://kotlinlang.org/docs/flow.html)
- [Testing coroutines on Android](https://developer.android.com/kotlin/coroutines/test)
