---
name: structure-android-architecture-with-viewmodels
description: Structure an Android screen as repository, ViewModel and stateless UI with one StateFlow of UI state and safe coroutine scopes. Use when a ViewModel holds a Context, screens refetch on rotation, collection keeps running in the background, snackbars repeat after rotation, or writes are cancelled when the user leaves. Not for state after the process is killed; see handle-android-process-death.
license: MIT
metadata:
  subcategory: android
  technologies: kotlin, android, jetpack, coroutines
  stage: design
  level: mid
  environment: android
  tools: android studio, junit
  outputs: ui state model, viewmodel, repository interface, viewmodel tests
  related: handle-android-process-death, fix-jetpack-compose-recomposition, structure-kotlin-coroutines-and-flows, build-offline-first-mobile-sync, model-state-machines-explicitly
  version: '1.0'
  provenance: original
---

# Structure Android architecture with ViewModels

End state: the UI renders one immutable state object and sends events; the ViewModel turns repository flows into that state; data outlives any screen because the repository owns it.

## Discover

- Follow the project's dependency injection and navigation. Do not introduce Hilt or Navigation 3 as part of a screen refactor.
- Search ViewModels for `Context`, `View`, `NavController` and `Activity` fields. Each is a leak across configuration changes.
- Search UI code for `launch { flow.collect` without `repeatOnLifecycle`. Those collectors keep running while the app is stopped.

## Workflow

1. **Model the state as something the user can see**, not as independent flags:

   ```kotlin
   sealed interface OrdersUiState {
       data object Loading : OrdersUiState
       data class Ready(val orders: List<OrderRow>, val refreshing: Boolean) : OrdersUiState
       data class Failed(val message: Int) : OrdersUiState
   }
   ```

2. **Derive it** instead of pushing into a `MutableStateFlow` from `init`:

   ```kotlin
   val state: StateFlow<OrdersUiState> = repository.orders()
       .map<List<Order>, OrdersUiState> { OrdersUiState.Ready(it.toRows(), false) }
       .catch { emit(OrdersUiState.Failed(R.string.orders_error)) }
       .stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), OrdersUiState.Loading)
   ```

3. **Collect with `collectAsStateWithLifecycle()`** in Compose or `repeatOnLifecycle(STARTED)` in Views. The 5-second stop timeout outlasts a rotation, so upstream survives it but stops when the app is truly in the background.
4. **Make the repository the single source of truth.** The network writes to the database and the UI observes the database. Refresh returns success or failure, not data.
5. **Choose a scope by who needs the result.** Reads use `viewModelScope`. A write that must finish after the user leaves uses an injected application scope, or WorkManager if it must survive process death.
6. **Represent one-off messages as state** with an ID, and have the UI report when each was shown.
7. **Scope a ViewModel to the navigation graph** only when several screens edit one draft; otherwise scope to the destination.

## Pitfalls

- **`SharedFlow` for navigation or errors drops events** with no collector, exactly during rotation. A `Channel` buffers, but can still lose the one in flight at cancellation.
- **`runCatching` around suspend calls** swallows `CancellationException`, so cancelled work continues. Catch specific exceptions or rethrow cancellation.
- **`stateIn` inside a function** starts a new shared flow on every call. It belongs in a property.
- **`.catch` ends the flow.** After an emission of `Failed`, the upstream never recovers unless a retry trigger restarts it with `flatMapLatest`.
- **A use-case class that only forwards one call** adds files, not structure. Create one when two ViewModels share real logic.
- **`stateIn` conflates.** Tests expecting every intermediate value will be flaky; assert the final state.

## Verify

- Unit-test with `runTest` and `Dispatchers.setMain`. With `WhileSubscribed`, a test must collect `state` in `backgroundScope` or it only ever sees `Loading`.
- Rotate during a load: one network request in the log, and the message appears once.
- Press Home, wait 10 seconds, and confirm the database query and location collectors stopped.
- Leave the screen immediately after tapping Save and check that the write completed.

## References

- [Guide to app architecture](https://developer.android.com/topic/architecture)
- [StateFlow and SharedFlow](https://developer.android.com/kotlin/flow/stateflow-and-sharedflow)
- [Save UI states](https://developer.android.com/topic/libraries/architecture/saving-states)
