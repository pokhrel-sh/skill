---
name: structure-dart-isolates-and-async
description: Keep Dart and Flutter code responsive by separating asynchronous waiting from CPU work, moving the latter to isolates with cheap message passing, and handling errors and cancellation. Use for jank while parsing JSON, "Illegal argument in isolate message", awaits that still freeze the UI, unhandled async exceptions, or plugins failing in a background isolate. Not for widget rebuild cost.
license: MIT
metadata:
  subcategory: emerging
  technologies: dart, flutter
  stage: implement
  level: mid
  environment: any
  tools: dart devtools
  outputs: isolate worker, async error handling, responsiveness measurement
  related: optimize-flutter-rendering-jank, structure-flutter-state-management, write-flutter-platform-channels
  version: '1.0'
  provenance: original
---

# Structure Dart isolates and async code

End state: no synchronous block on the main isolate exceeds the frame budget, background work reports its errors, and leaving a screen stops its work.

## Decisions

| Work | Use |
|---|---|
| Waiting for network, files, a database plugin | Plain `async`, on the main isolate |
| One computation longer than a few milliseconds | `Isolate.run(() => …)` |
| Repeated tasks, or expensive set-up such as a loaded model | A long-lived isolate with ports |
| Long computation on the web | Chunk it, or a web worker; `dart:isolate` is unavailable there |

A frame at 120 Hz lasts 8 ms, and layout needs part of it. Measure on a low-end phone in profile mode: debug builds are several times slower, and desktop hides the problem.

## Workflow

1. **Confirm that it is CPU time.** In the DevTools CPU profiler, a wide frame under your function on the UI thread is a candidate for an isolate. A gap is waiting, and an isolate will not help.
2. **Move the whole pipeline, not only the parse.** Send raw bytes, decode and build the model objects in the isolate, return the finished list. Decoding there and mapping on the main isolate brings half the jank back.

   ```dart
   Future<List<Order>> loadOrders(Uint8List bytes) => Isolate.run(() {
         final json = jsonDecode(utf8.decode(bytes)) as List<Object?>;
         return [for (final e in json) Order.fromJson(e! as Map<String, Object?>)];
       });
   ```

   Messages between isolates are copied, but the *result* of `Isolate.run` is handed over without a copy, because the isolate exits.
3. **Keep closures clean.** A closure sends its whole captured context, including variables that only a sibling closure uses. Capturing `this`, a `BuildContext`, a controller or a socket raises "Illegal argument in isolate message". Build the closure in a top-level or static function whose parameters are the inputs.
4. **For large buffers to a long-lived isolate**, wrap them in `TransferableTypedData`. It can be materialised only once.
5. **For plugins in a background isolate**, pass `RootIsolateToken.instance!` along and call `BackgroundIsolateBinaryMessenger.ensureInitialized(token)` first.
6. **Handle errors on long-lived isolates explicitly**: add `onError` and `onExit` ports when spawning. Otherwise a crash leaves the caller waiting for a reply that never comes.
7. **Design cancellation.** Futures cannot be cancelled. Kill the isolate, or send a stop message that the loop checks; after each `await` in a widget test `context.mounted` before using it.

## Pitfalls

- **`async` does not mean background.** The body runs synchronously up to the first `await`, and awaiting a completed future continues in the microtask queue, which runs to empty before the next frame. To let the UI draw between chunks use `await Future<void>.delayed(Duration.zero)`.
- **An isolate per list item** costs more in start-up and copying than it saves. Batch the work, with at most about one isolate per core.
- **Globals are not shared.** Each isolate initialises its own copy of static fields, so a singleton configured in `main` is unconfigured there.
- **`Future.wait` reports only the first error** and, by default, only after all have finished. For a record, `(a(), b()).wait` throws `ParallelWaitError` with every result and error.
- **`unawaited(f())`** silences the lint, not the failure. The error still goes to the zone as unhandled. Attach `catchError`, or handle it inside `f`.
- **Synchronous FFI calls** block the calling isolate for their full duration, main one included.
- **Broadcast stream listeners** that are never cancelled keep the state object alive. Cancel in `dispose`.

## Verify

- In profile mode, record the interaction before and after. The UI thread has no slice above the budget.
- Throw inside the isolate and assert that the caller receives the exception with a stack trace.
- Leave the screen mid-task in an integration test. No `setState` after dispose, and the isolate count in DevTools returns to its earlier value.
- Turn on the `unawaited_futures` and `discarded_futures` lints and resolve what they report.

## References

- [Dart: isolates](https://dart.dev/language/isolates)
- [Flutter: concurrency and isolates](https://docs.flutter.dev/perf/isolates)
- [Isolate.run](https://api.dart.dev/dart-isolate/Isolate/run.html)
- [ParallelWaitError](https://api.dart.dev/dart-async/ParallelWaitError-class.html)
