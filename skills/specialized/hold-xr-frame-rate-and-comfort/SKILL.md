---
name: hold-xr-frame-rate-and-comfort
description: Keep VR and mixed reality applications at display rate and free of nausea triggers by budgeting frames, tuning resolution and foveation, and choosing safe locomotion. Use when users report motion sickness, the headset shows judder or black edges on head turns, frame time misses 11.1 ms at 90 Hz, or the headset throttles after ten minutes. Not for API setup; see build-openxr-applications or build-webxr-experiences.
license: MIT
metadata:
  subcategory: xr
  technologies: openxr, unity, unreal, webxr
  stage: optimize
  level: senior
  environment: vr and ar headsets
  tools: headset vendor profiler, renderdoc
  outputs: frame budget, comfort settings, thermal soak results
  related: build-openxr-applications, build-webxr-experiences, build-visionos-applications, set-game-frame-and-memory-budgets, reduce-draw-calls-and-overdraw
  version: '1.0'
  provenance: original
---

# Hold XR frame rate and comfort

End state: no missed frames in a 20-minute soak on the slowest supported headset, and no camera motion that the user did not cause, unless they opted in.

## Workflow

1. **Set the budget from the display rate**: 13.9 ms at 72 Hz, 11.1 at 90, 8.3 at 120. Reserve part of it for the compositor and plan the app for about 80 percent of the interval.
2. **Read compositor statistics, not the engine's FPS counter.** Reprojection shows the display rate while the app delivers half. Look for stale, dropped or reprojected frames in the vendor's tool.
3. **Find the limiting side.** Halve the eye resolution. If frame time falls sharply, you are fragment-bound. If it barely moves, look at draw calls, CPU simulation or vertex load.
4. **Apply savings in this order:**
   - Single-pass stereo (multiview), if both eyes are drawn separately.
   - Fixed or eye-tracked foveated rendering.
   - Remove post-processing. On tile-based mobile GPUs each full-screen pass forces a resolve and reload of the tile memory.
   - Keep 4x MSAA with a forward renderer; it is cheap on tiled GPUs and beats temporal anti-aliasing, which smears under head motion.
   - Render text and UI as a compositor quad layer, which is sampled once at full sharpness.
5. **Sample the head pose late**, immediately before encoding the view matrices, using the predicted display time.
6. **Soak for 20 minutes on battery**, since standalone headsets reduce clocks when hot. Tune to the throttled state.

## Comfort decisions

| Need to move the user | Safest first |
|---|---|
| Travel | Room-scale walking, then teleport with a short fade, then smooth motion with a vignette |
| Turning | Snap turns of 30 to 45 degrees; smooth turning is an option, off by default |
| Vehicles | A fixed cockpit frame, constant velocity, no roll |
| Cutscenes | Move the world or fade; never take over the camera |

Keep sustained interface content at about 1 to 2 m or more, since headsets have a fixed focal distance and nearer content strains the eyes.

## Pitfalls

- A single dropped frame during a head turn is more noticeable than a uniformly lower rate. Optimise the 99th percentile.
- Black borders during head turns come from late frames shown through rotational reprojection, not from the field of view.
- Head bob, camera shake and field-of-view kicks from flat-screen games are direct nausea triggers.
- Applying smoothing or a lerp to the head camera adds latency that users feel but cannot name.
- Changing the interpupillary scale to "fix" depth alters the perceived world size.
- Loading on the main thread freezes tracking. Show a compositor layer during loads and keep submitting frames.
- Developers adapt within days, so their own comfort is not evidence.

## Verify

- Capture vendor metrics for the full soak: missed frames, GPU level and temperature, on every supported headset.
- Fast head turns in the heaviest scene show no missed frames in the trace.
- At least five people without VR experience complete a session and score a simulator sickness questionnaire before and after.
- Defaults on a fresh install are the comfortable options.

## References

- [OpenXR specification, frame synchronization](https://registry.khronos.org/OpenXR/specs/1.1/html/xrspec.html#frame-synchronization)
- [Meta, VR locomotion comfort and usability](https://developers.meta.com/horizon/resources/locomotion-comfort-usability/)
- [WebXR performance guide on MDN](https://developer.mozilla.org/en-US/docs/Web/API/WebXR_Device_API/Performance)
