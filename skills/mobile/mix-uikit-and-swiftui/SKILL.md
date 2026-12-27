---
name: mix-uikit-and-swiftui
description: Embed SwiftUI in UIKit and UIKit in SwiftUI with correct containment, sizing, coordinators and scene lifecycle. Use when a hosted view has the wrong height or jumps, a UIViewRepresentable fights the user or loops, delegate callbacks act on stale data, SwiftUI cells flicker, or an app fails to launch after building with the iOS 27 SDK. Not for pure SwiftUI state design; see structure-swiftui-state-and-observation.
license: MIT
metadata:
  subcategory: ios
  technologies: swift, uikit, swiftui
  stage: implement
  level: mid
  environment: ios
  tools: xcode, view debugger
  outputs: hosting or representable bridge, scene lifecycle migration
  related: structure-swiftui-state-and-observation, fix-swiftui-performance-problems, bridge-swift-and-objective-c, prevent-swift-retain-cycles
  version: '1.0'
  provenance: original
---

# Mix UIKit and SwiftUI

End state: each boundary has one owner of state and one owner of layout, and both frameworks see normal appearance and lifecycle events.

## Discover

- Building with the iOS 27 SDK? UIKit apps without the scene-based life cycle do not launch. Look for `UIApplicationSceneManifest` in `Info.plist` or `application(_:configurationForConnecting:options:)`. The earlier warning reads "UIScene lifecycle will soon be required". Only scene adoption is mandatory, not multiple windows.
- Which side owns navigation? A `NavigationStack` inside a `UINavigationController` produces double bars. Pick one per flow.

## Workflow

1. **SwiftUI in UIKit.** Use `UIHostingController` and complete the containment sequence: `addChild`, add the view, constrain it, `didMove(toParent:)`. Adding only `.view` renders, but the environment, safe area and `onAppear` misbehave.
2. **Let content set its size** with `hosting.sizingOptions = .intrinsicContentSize` (iOS 16) when Auto Layout must follow the SwiftUI height. Skip it for full-screen hosts.
3. **Cells.** Assign `UIHostingConfiguration` to `contentConfiguration` (iOS 16) rather than managing a hosting controller per cell. Keep selection and drafts in the model, because cell reuse resets view-local state.
4. **UIKit in SwiftUI.** Create once in `makeUIView`, push changes in `updateUIView`, report changes through the coordinator, and tear down in the static `dismantleUIView`.

   ```swift
   func updateUIView(_ view: UITextView, context: Context) {
       context.coordinator.parent = self
       if view.text != text { view.text = text }
   }

   final class Coordinator: NSObject, UITextViewDelegate {
       var parent: NoteEditor
       init(_ parent: NoteEditor) { self.parent = parent }
       func textViewDidChange(_ view: UITextView) { parent.text = view.text }
   }
   ```

5. **Answer size proposals** with `sizeThatFits(_:uiView:context:)` when the wrapped view has no useful intrinsic size.
6. **Share state through one `@Observable` model.** UIKit tracks observable reads in `layoutSubviews` and `viewWillLayoutSubviews` automatically from iOS 26. On iOS 18 that needs the `UIObservationTrackingEnabled` key in `Info.plist`; earlier systems need explicit callbacks.

## Pitfalls

- **Stale coordinator.** `makeCoordinator` runs once while the representable struct is recreated constantly. Without `context.coordinator.parent = self`, callbacks write to the first binding ever passed.
- **Unconditional assignment in `updateUIView`.** Setting `text` moves the caret and can re-enter the delegate. Compare first.
- **"Modifying state during view update"** means a delegate fired synchronously from `updateUIView`. Suppress callbacks while applying programmatic changes.
- **Touching `frame`, `bounds`, `center` or `transform` of the wrapped root view.** SwiftUI owns those. Wrap the control in a container and transform the child.
- **Environment does not cross hosting controllers.** Inject observable models into each root view you create.
- **Moving to scenes silently orphans app delegate hooks**: `applicationDidBecomeActive`, `open url` and `continue userActivity` are delivered to the scene delegate, including the cold-start link in `connectionOptions`.

## Verify

- Type in the middle of existing text while the model updates. The caret stays put.
- Present and dismiss the host 20 times, then check the memory graph for leftover controllers or coordinators.
- Test Dynamic Type at the largest accessibility size, rotation, and right-to-left layout across the boundary.
- Cold-start from a universal link, a notification and the icon using a build made with the current SDK.

## References

- [UIViewRepresentable](https://developer.apple.com/documentation/swiftui/uiviewrepresentable)
- [UIHostingConfiguration](https://developer.apple.com/documentation/swiftui/uihostingconfiguration)
- [TN3187: Migrating to the UIKit scene-based life cycle](https://developer.apple.com/documentation/technotes/tn3187-migrating-to-the-uikit-scene-based-life-cycle)
