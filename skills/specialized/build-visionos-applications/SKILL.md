---
name: build-visionos-applications
description: Build visionOS apps with the right mix of windows, volumes and immersive spaces, gaze-safe interaction, ARKit data and RealityKit or Metal rendering. Use when hand or plane tracking returns nothing, gaze position is unavailable to code, an immersive space will not open, or a Metal app is terminated for stalled frames. Not for iPhone SwiftUI performance; see fix-swiftui-performance-problems.
license: MIT
metadata:
  subcategory: xr
  technologies: visionos, swiftui, realitykit, arkit, metal
  stage: implement
  level: senior
  environment: apple vision pro
  tools: xcode, instruments, reality composer pro
  outputs: scene structure, interaction model, device performance trace
  related: hold-xr-frame-rate-and-comfort, structure-swiftui-state-and-observation, fix-swiftui-performance-problems, build-openxr-applications
  version: '1.0'
  provenance: original
---

# Build visionOS applications

End state: an app that works in the Shared Space with system gestures, requests an immersive space only when it needs one, and holds display rate in a trace from a real device.

## Decisions

| Need | Scene |
|---|---|
| 2D interface, documents | `WindowGroup` |
| A bounded 3D object beside other apps | `WindowGroup` with `.windowStyle(.volumetric)` |
| Unbounded content, ARKit data, custom hand gestures | `ImmersiveSpace`, `.mixed` style |
| Full environment replacement | `ImmersiveSpace`, `.progressive` before `.full` |
| Custom engine | `ImmersiveSpace` with `CompositorLayer` and Metal |

Only one immersive space can be open at a time across the system, and `openImmersiveSpace` is asynchronous. Handle `.error` and `.userCancelled`.

## Workflow

1. **Design without gaze data.** The system keeps eye position private: the app learns the target only when the user pinches. Provide feedback with `.hoverEffect` or `HoverEffectComponent`, which the system renders outside your process. Do not plan analytics or logic that need the gaze point.
2. **Make entities interactive explicitly.** A RealityKit entity needs both an `InputTargetComponent` and a `CollisionComponent`. Lacking either, taps pass through with no warning.
3. **Request ARKit data in an open immersive space.** Providers deliver nothing in the Shared Space. Add `NSHandsTrackingUsageDescription` or `NSWorldSensingUsageDescription`, check `isSupported`, and handle refusal with an alternative path.
4. **Distinguish world tracking from world sensing.** `WorldTrackingProvider` needs no authorisation; planes, scene meshes and image tracking do.
5. **Read frame data at the correct time.** For Metal, query the device anchor for the predicted presentation time and wait until the optimal input time, so that the pose is fresh.
6. **Keep content comfortable**: place windows at or slightly below eye level, use interactive targets of at least 60 points, and avoid moving large objects towards the user.

## Rendering facts

- SwiftUI and RealityKit content is drawn by a shared render server. Your app can be idle while its materials or transparency make that server miss deadlines, so CPU time in your process looks fine.
- The display usually runs at 90 Hz and may be higher in some conditions. A Metal app must pace to it. The system terminates an app that stalls frame submission too long.
- Overlapping transparent surfaces are costly because the display has very high resolution. Reduce overdraw before reducing triangles.

## Pitfalls

- The simulator has no hand tracking, no room sensing and a different rendering pipeline. A smooth simulator run says nothing about the device.
- Points are not metres. Use `PhysicalMetric` or the conversion API when a SwiftUI size must match a RealityKit one, and mind that the y axis points down in one and up in the other.
- Volumes have a bounded size and clip content at the edge.
- Dismissing an immersive space through the Digital Crown skips your close button. Drive state from `scenePhase` or `onDisappear`.
- Attaching heavy work to `RealityView`'s `update` closure runs it on every SwiftUI state change.

## Verify

- Deny every permission on the device. The app still has a usable path.
- Record the RealityKit Trace template in Instruments on hardware, or Metal System Trace for Compositor Services, and find no missed render deadlines during the heaviest scene.
- Complete the main tasks with VoiceOver and with Dwell Control.
- Press the Digital Crown at each step and reopen. State is consistent.

## References

- [Understanding the visionOS render pipeline](https://developer.apple.com/documentation/visionos/understanding-the-visionos-render-pipeline)
- [Setting up access to ARKit data](https://developer.apple.com/documentation/visionos/setting-up-access-to-arkit-data)
- [HoverEffectComponent](https://developer.apple.com/documentation/realitykit/hovereffectcomponent)
- [Compositor Services frame](https://developer.apple.com/documentation/compositorservices/layerrenderer/frame)
