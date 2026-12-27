---
name: structure-swiftui-state-and-observation
description: Decide who owns each piece of SwiftUI state and wire it with @State, @Binding, @Observable, @Bindable and the environment. Use when a view does not update after a model change, state resets on navigation, a model is recreated on every parent refresh, or when migrating ObservableObject and @Published to Observation. Not for measuring slow updates; see fix-swiftui-performance-problems.
license: MIT
metadata:
  subcategory: ios
  technologies: swift, swiftui, observation
  stage: design
  level: mid
  environment: ios
  tools: xcode
  outputs: state ownership map, migrated models, preview and unit tests
  related: fix-swiftui-performance-problems, mix-uikit-and-swiftui, adopt-swift-strict-concurrency, prevent-swift-retain-cycles
  version: '1.0'
  provenance: original
---

# Structure SwiftUI state and observation

End state: every mutable value has exactly one owner, views below it receive a value, a binding or a reference, and nothing is copied into `@State` and then expected to stay in sync.

## Discover

- Deployment target. Observation needs iOS 17; below that, stay on `ObservableObject` and `@StateObject`.
- Xcode version. Built with Xcode 27, `@State` is a macro that creates a class instance once per view lifetime. Older toolchains re-run the initializer each time the parent rebuilds the view struct and throw the extra object away, so side effects in a model's `init` fire repeatedly.
- `grep -rn "State(initialValue:" --include='*.swift' .` finds the usual source of stale copies.

## Decisions

| The view... | Use |
|---|---|
| creates and owns the value or model | `@State private var` |
| edits a value owned above | `@Binding` |
| only reads an `@Observable` model passed in | plain `let` |
| needs `$model.field` on a model it did not create | `@Bindable var` |
| sits many levels below the owner | `.environment(model)` with `@Environment(Model.self)` |

## Workflow

1. List each mutable value with the lowest common ancestor of the views that use it. That ancestor owns it.
2. Convert models: replace `ObservableObject` with `@Observable`, delete `@Published`, and mark caches, loggers and tasks `@ObservationIgnored`.
3. Change the wrappers in the same commit: `@StateObject` to `@State`, `@ObservedObject` to a plain property or `@Bindable`, `@EnvironmentObject` to `@Environment(Type.self)`. Leftover old wrappers fail to compile, but a forgotten `.environment(model)` injection only fails when that screen opens.
4. Isolate UI models to `@MainActor`, and move network or disk work into a dependency.
5. To reset a subtree for a different entity, give it `.id(entity.id)`. Assigning the new entity to an existing `@State` through `init` has no effect after the first appearance.

```swift
@MainActor @Observable
final class EditorModel {
    var title = ""
    @ObservationIgnored private var saveTask: Task<Void, Never>?
}

struct EditorView: View {
    @State private var model = EditorModel()
    var body: some View { TitleField(model: model) }
}

struct TitleField: View {
    @Bindable var model: EditorModel
    var body: some View { TextField("Title", text: $model.title) }
}
```

## Pitfalls

- **Reads outside `body` are not tracked.** A property read only inside a `Task` or button closure registers no dependency, so the view looks frozen even though the model changed.
- **A computed property backed by `UserDefaults` or another untracked store never triggers updates.** Observation instruments stored properties only.
- **Missing environment objects crash at runtime**, including in sheets hosted by a separate `UIHostingController`. Declare the property optional when absence is legitimate.
- **Default plus `init` assignment.** Under Xcode 27, giving a `@State` property a default and then assigning a different value in `init` can fail to compile. Declare only the type and initialise it once.
- **Conditional branches change identity.** Swapping `if a { Row() } else { Row() }` destroys the row's state; vary a modifier argument instead.

## Verify

- Add `let _ = Self._printChanges()` to a suspect body in a debug build. The output names the property that caused the refresh, or `@self` when the parent passed a new value.
- Unit-test the model without a view: mutate it and assert its public state.
- Push, pop and re-enter the screen, rotate, and open the sheet variant. Drafts survive only where the ownership map says they should.
- Log in the model's `init` and confirm one line per screen visit.

## References

- [Migrating from ObservableObject to the Observable macro](https://developer.apple.com/documentation/swiftui/migrating-from-the-observable-object-protocol-to-the-observable-macro)
- [SwiftUI updates, including the State macro](https://developer.apple.com/documentation/updates/swiftui)
