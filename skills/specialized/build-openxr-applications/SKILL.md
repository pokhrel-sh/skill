---
name: build-openxr-applications
description: Write native OpenXR applications with a correct session state machine, frame loop, swapchains and action bindings across runtimes. Use when calls return XR_ERROR_CALL_ORDER_INVALID or XR_ERROR_SESSION_NOT_RUNNING, controllers work on one headset but not another, the image is black, or tracked objects lag behind the hand. Not for browser XR; see build-webxr-experiences.
license: MIT
metadata:
  subcategory: xr
  technologies: openxr, c++, vulkan
  stage: implement
  level: senior
  environment: vr and ar headsets
  tools: openxr loader, openxr validation layer
  outputs: session loop, swapchain rendering, action sets with bindings
  related: hold-xr-frame-rate-and-comfort, build-webxr-experiences, debug-frames-with-renderdoc, build-visionos-applications
  version: '1.0'
  provenance: original
---

# Build OpenXR applications

End state: an application that starts, pauses, loses focus and exits cleanly on at least two vendors' runtimes with the core validation layer silent.

## Discover

- Enumerate extensions with `xrEnumerateInstanceExtensionProperties` and enable only those present. Creation fails if one is missing.
- Check the active runtime. On desktop it is set in the registry or `active_runtime.json`, and it may not be the headset you expect. Override it with `XR_RUNTIME_JSON`.
- Enable `XR_APILAYER_LUNARG_core_validation` in development.

## Workflow

1. **Let the runtime choose the GPU.** Call the graphics-requirements function, then with Vulkan use `XR_KHR_vulkan_enable2` so the runtime creates or approves the instance and device. Choosing your own adapter fails on laptops with two GPUs.
2. **Drive everything from session state events.** Begin the session at `READY`, run the frame loop, and call `xrEndSession` at `STOPPING`. Nothing is rendered before `READY`. Input arrives only in `FOCUSED`, so pause gameplay in `VISIBLE`.
3. **Follow the frame order without exception:**

   ```text
   xrWaitFrame      -> predictedDisplayTime, shouldRender
   xrBeginFrame
     if shouldRender:
       xrLocateViews(predictedDisplayTime)
       per swapchain: acquire -> wait -> render -> release
   xrEndFrame(displayTime = predictedDisplayTime, layers or none)
   ```

   When `shouldRender` is false you still begin and end the frame, submitting no layers. Skipping those calls produces the call-order error on a later frame.
4. **Locate everything at the predicted display time**, not at "now". That covers views, controllers and hands. Mixing times makes held objects swim.
5. **Use the acquired image index** as returned. The acquisition order is undefined in the specification.
6. **Set up actions before attaching.** Create action sets, suggest bindings for each interaction profile, then call `xrAttachSessionActionSets` exactly once. Later suggestions return `XR_ERROR_ACTIONSETS_ALREADY_ATTACHED`.
7. **Suggest bindings for every controller you own**, plus `/interaction_profiles/khr/simple_controller` as a fallback. Runtimes remap from what you suggest.

## Pitfalls

- **Black image, no error:** the projection layer carries the wrong space or a zero-sized `imageRect`, the swapchain was never released before `xrEndFrame`, or the blend mode was not one of those enumerated.
- View poses can be invalid. Check `XR_VIEW_STATE_ORIENTATION_VALID_BIT` before using them, or tracking loss yields NaN matrices.
- Projections are asymmetric. Build the matrix from the four `fov` angles; a symmetric field of view gives eye strain rather than an obvious fault.
- Use an sRGB swapchain format, otherwise the compositor treats linear values as encoded and the picture is dark or washed out.
- Grip pose is for held objects, aim pose for pointing. Using grip for a laser makes it tilt differently on every controller.
- `LOCAL` space may be re-centred by the user. Handle the reference-space-change event, and use `STAGE` or `LOCAL_FLOOR` where floor height matters.
- `XR_SESSION_LOSS_PENDING` is a success code. Code that checks only for failure ignores it.
- With a pipelined renderer, `xrWaitFrame` may run on another thread, but the next wait blocks until the previous frame has begun.

## Verify

- Remove the headset, open the system menu, put it back on and quit from the menu. Each time the log shows the matching state change and no error.
- Run on two runtimes, or one plus Monado's simulated device in CI.
- A one-metre cube placed one metre away appears that size when checked against a real object.
- An object attached to the grip pose shows no visible lag during quick movements.

## References

- [OpenXR 1.1 specification](https://registry.khronos.org/OpenXR/specs/1.1/html/xrspec.html)
- [OpenXR tutorial by Khronos](https://openxr-tutorial.com/)
- [OpenXR SDK source with hello_xr](https://github.com/KhronosGroup/OpenXR-SDK-Source)
