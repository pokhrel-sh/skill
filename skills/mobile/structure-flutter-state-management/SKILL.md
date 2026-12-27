---
name: structure-flutter-state-management
description: Decide where Flutter state lives and which tool holds it, covering setState, ValueNotifier, Provider, Riverpod and Bloc, with view models and repositories. Use when setState calls are scattered, "setState() called after dispose()" or "Looking up a deactivated widget's ancestor" appears, whole screens rebuild, or a team is debating Bloc against Riverpod. Not for frame profiling; see optimize-flutter-rendering-jank.
license: MIT
metadata:
  subcategory: cross-platform
  technologies: dart, flutter, riverpod, bloc
  stage: design
  level: mid
  environment: ios and android
  tools: flutter test, flutter devtools
  outputs: state placement rules, view model or notifier, unit tests
  related: optimize-flutter-rendering-jank, structure-dart-isolates-and-async, model-state-machines-explicitly, choose-react-state-management, build-offline-first-mobile-sync
  version: '1.0'
  provenance: original
---

# Structure Flutter state management

End state: widget-local state stays in widgets, shared state has one owner outside the tree, data comes from repositories, and logic is testable without pumping a widget.

## Discover

- Read `pubspec.yaml`. If one state package is already dominant, extend it. A second library costs more than an imperfect first one.
- Search for `setState` after an `await`, for network calls in `build` or `initState`, and for providers or blocs created inside `build`.

## Decisions

| State | Holder |
|---|---|
| Animation, focus, text controller, expanded flag | `StatefulWidget` |
| One value watched by one small subtree | `ValueNotifier` with `ValueListenableBuilder` |
| Screen data plus commands | View model: `ChangeNotifier`, Riverpod `Notifier` or `Cubit` |
| Flows where the event history matters: checkout, realtime, debounced search | `Bloc` with events and transformers |
| Many derived values that depend on each other | Riverpod providers |
| Server data | Repository with a cache; the view model exposes a view of it |

Between Riverpod and Bloc, choose by what the team needs to review: Bloc gives an explicit event log and uniform structure at the price of more code. Riverpod gives dependency tracking and disposal, but its behaviour is less visible in one place.

## Workflow

1. Pick one screen with real complexity and move it end to end as the reference.
2. Extract a repository first. It returns domain objects and hides the HTTP client, so the state layer can change later without touching data code.
3. Model screen state as a sealed class with exhaustive `switch`, instead of three nullable fields:

   ```dart
   sealed class CartState {}
   final class CartLoading extends CartState {}
   final class CartReady extends CartState {
     CartReady(this.items);
     final List<CartItem> items;
   }
   final class CartFailed extends CartState {
     CartFailed(this.retryable);
     final bool retryable;
   }
   ```

4. Subscribe narrowly with `context.select`, `ref.watch(p.select(...))` or `BlocSelector`.
5. Send one-off effects such as navigation and snackbars through `ref.listen` or `BlocListener`, never from `build`.
6. Convert remaining screens when you touch them. Mixed styles are acceptable if each screen uses one.

## Pitfalls

- **Mutating a list and emitting it again does nothing.** Bloc and Riverpod drop states equal to the previous one, and the same instance is equal to itself. Emit a new list.
- **`BlocProvider(create:)` versus `.value`.** `create` closes the bloc. Using `create` to pass an existing bloc to a new route closes it for the old one.
- **Dialogs and routes sit above your provider.** A provider placed inside a page is not visible from `showDialog`; pass the value in.
- **After an `await`, check `context.mounted`** before using the context. The analyzer rule `use_build_context_synchronously` catches most cases.
- **Riverpod 3 retries failed providers with exponential backoff** by default. A 401 or validation error is then repeated; configure `retry` for such cases.
- **`ref.read` inside `build`** returns a value that never updates.
- **Forgotten `dispose`** on controllers, subscriptions and timers keeps old screens alive.

## Verify

- Unit-test the notifier or bloc with a fake repository: loading, success, failure, retry, and two overlapping requests where the slower response must not win.
- In DevTools, count rebuilds while typing. Only the field and its dependants should change.
- Open and close a screen ten times and check for undisposed controllers in the memory view.
- Enable `cancel_subscriptions` and `close_sinks` in `analysis_options.yaml`.

## References

- [Flutter architecture guide](https://docs.flutter.dev/app-architecture/guide)
- [State management options](https://docs.flutter.dev/data-and-backend/state-mgmt/options)
- [Bloc architecture](https://bloclibrary.dev/architecture/)
- [What's new in Riverpod 3](https://riverpod.dev/docs/whats_new)
