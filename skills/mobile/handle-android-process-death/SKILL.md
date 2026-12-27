---
name: handle-android-process-death
description: Make an Android app restore screens, drafts and navigation after the system kills its process. Use when users report losing a form after switching apps, crashes appear only on resume with null singletons or uninitialized lateinit, TransactionTooLargeException shows on stop, or "Don't keep activities" passes but production fails. Not for rotation alone; see structure-android-architecture-with-viewmodels.
license: MIT
metadata:
  subcategory: android
  technologies: kotlin, android, jetpack compose
  stage: debug
  level: mid
  environment: android
  tools: adb, android studio
  outputs: state inventory, restoration code, process death test
  related: structure-android-architecture-with-viewmodels, build-offline-first-mobile-sync, symbolicate-and-triage-mobile-crashes, schedule-android-work-with-workmanager
  version: '1.0'
  provenance: original
---

# Handle Android process death

End state: returning to the app after its process was killed shows the same screen with the same input, and no code assumes an earlier screen ran first.

## Workflow

1. **Reproduce it properly.** Open the deep screen, enter data, press Home, then kill the process and return from Recents:

   ```bash
   adb shell input keyevent KEYCODE_HOME
   adb shell am kill "$APP_ID"
   adb shell pidof "$APP_ID" || echo "process is gone"
   ```

   `am kill` only touches background processes, so Home must come first. `am force-stop` is the wrong tool: it discards the saved state you are testing.
2. **Inventory state** for each screen and give every item one home:

   | State | Home |
   |---|---|
   | Typed text, selected tab, scroll, filter, entity ID | `rememberSaveable`, `SavedStateHandle` or `onSaveInstanceState` |
   | Draft the user would be angry to lose | Database or DataStore, written as they type with a debounce |
   | Loaded lists and images | Not saved; reload from the ID |
   | Session, feature flags, dependency graph | Rebuilt in `Application` or lazily, never by a login screen |

3. **Read arguments from `SavedStateHandle`** in the ViewModel, so the entity ID survives with the back stack entry:

   ```kotlin
   class NoteViewModel(private val saved: SavedStateHandle, repo: NoteRepository) : ViewModel() {
       private val id: String = checkNotNull(saved["noteId"])
       val query: StateFlow<String> = saved.getStateFlow("query", "")
       fun onQuery(value: String) { saved["query"] = value }
   }
   ```

4. **Remove order dependencies.** Android recreates the top activity directly, so the splash or main activity may never run. Any `lateinit` or static field set there is empty.
5. **Handle results that arrive after recreation.** Register activity result launchers unconditionally during creation; a launcher registered in a click handler misses the camera or picker result.
6. **Decide on expiry.** For secrets, or after a long absence, restoring may be wrong. Send the user to a safe start screen on purpose.

## Pitfalls

- **"Don't keep activities" is a different test.** It destroys activities but keeps the process, so singletons and static fields survive and hide the bug.
- **ViewModels do not survive.** They outlast configuration changes only.
- **`TransactionTooLargeException`** is thrown on stop, far from the culprit. The binder buffer is about 1 MB shared by all transactions of the process. Save identifiers, not lists or bitmaps, and keep navigation arguments small too.
- **Saved state is dropped when the user swipes the app away, presses Back out of it, or reboots.** Anything that must survive those belongs on disk.
- **Custom classes in `rememberSaveable`** crash with "cannot be saved" unless they are parcelable or have a `Saver`.
- **An in-flight payment or upload.** After restoration, query its real status instead of trusting a saved `isSubmitting = true`, which otherwise shows a spinner forever.

## Verify

- Run the kill sequence on every screen that accepts input, including dialogs, nested graphs and multi-step flows.
- In UI tests use `StateRestorationTester` for composables. It checks saving and restoring but not lost singletons, so keep the `adb` test for one path per flow.
- Print saved state sizes in `onSaveInstanceState` during development and investigate any screen over a few tens of kilobytes.
- After release, watch crashes whose first frame is in `onCreate` with a non-null `savedInstanceState`.

## References

- [Save UI states](https://developer.android.com/topic/libraries/architecture/saving-states)
- [Processes and app lifecycle](https://developer.android.com/guide/components/activities/process-lifecycle)
- [Saved State module for ViewModel](https://developer.android.com/topic/libraries/architecture/viewmodel/viewmodel-savedstate)
