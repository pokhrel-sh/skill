---
name: profile-unity-cpu-and-gpu
description: Determine whether a Unity frame is limited by the main thread, render thread, GPU or vsync, then attribute the cost to a system. Use when a Unity game misses its frame rate, when Gfx.WaitForPresentOnGfxThread or WaitForTargetFPS dominates the Profiler, or when editor timings disagree with the device. Not for the C# allocation fixes themselves; see eliminate-unity-gc-allocations.
license: MIT
metadata:
  subcategory: unity
  technologies: unity, csharp
  stage: debug
  level: mid
  environment: unity editor, target device
  tools: unity profiler, profile analyzer, frame debugger
  outputs: bottleneck diagnosis, ranked cost list, comparable captures
  related: eliminate-unity-gc-allocations, profile-gpu-frames, debug-frames-with-renderdoc, optimize-games-for-low-end-hardware, set-game-frame-and-memory-budgets
  version: '1.0'
  provenance: original
---

# Profile Unity CPU and GPU

End state: a one-sentence diagnosis backed by a device capture ("GPU-bound at 1440p; the transparent pass is 9 ms of 21"), and a saved baseline to compare fixes against.

## Workflow

1. **Build a Development player for the real device** and enable *Autoconnect Profiler*. The editor simulates vsync, adds its own overhead and shares the GPU with other windows.
2. **Remove the cap to see the headroom**: set `QualitySettings.vSyncCount = 0` and raise `Application.targetFrameRate`. Android and iOS enforce vsync or a default cap of 30 or 60 regardless, so there compare busy time per thread with the budget.
3. **Classify the frame** from the Timeline view, using the table below.
4. **Confirm by experiment.** Halve the render scale: if frame time falls a lot, the limit is fragment or bandwidth cost. If nothing changes, it is CPU, vertex or a wait.
5. **Drill into the winner.** For CPU, use Hierarchy sorted by Self ms. For GPU, move to the Frame Debugger for draw order and then a vendor or RenderDoc capture.
6. **Instrument before Deep Profile.** Wrap suspects in a `static readonly ProfilerMarker` and `using (marker.Auto())`. Deep Profile inflates small, frequently called methods most, so it reorders the ranking.
7. **Capture about 300 frames** of a fixed route, save them, and compare before and after in the Profile Analyzer package by median and 95th percentile.

## Decisions

| Timeline shows | Diagnosis |
|---|---|
| Main thread in `WaitForTargetFPS` | Waiting for vsync or the cap: inside budget |
| Main thread in `Gfx.WaitForPresentOnGfxThread`, render thread in `Gfx.PresentFrame` | GPU-bound, unless a `WaitForTargetFPS` child shows it is vsync |
| Same main-thread wait, render thread busy in `Gfx.ProcessCommands` | Render-thread bound: too many draw calls or state changes |
| Render thread in `Gfx.WaitForCommands` | Main-thread bound |
| Main thread in `JobHandle.Complete` | A job was scheduled too late, or a sync point was forced |

## Pitfalls

- **Missing vsync by 0.5 ms costs a whole interval.** At 60 Hz, 17.2 ms displays as 33.3 ms, so a tiny regression looks like a halved frame rate. Optimise the busy time, not the displayed FPS.
- **`FrameTimingManager` results lag by four frames** and may be zero when the driver returns no timestamps. Do not pair them with the current frame's gameplay event.
- **Thermal throttling.** The first minute on a phone is faster than the tenth. Warm the device up before both captures.
- **Large "Other" or `EditorLoop` slices** mean the capture came from the editor.
- **A spike in the profiler's own frame.** Memory module detail and call-stack collection can cause it; disable modules you are not reading.
- **Averages hide hitches.** Select the spike frames individually; their cause is usually unrelated to the steady cost.

## Verify

- State which thread or unit is the limit, and the experiment that proved it.
- After the fix, the named marker drops by the expected amount and the limit moves elsewhere or falls under budget. If the marker shrank and frame time did not, the diagnosis was wrong.
- Repeat on the lowest supported device, with the saved capture attached to the change.
- Compare screenshots before and after, since rendering "wins" often come from something no longer being drawn.

## References

- [Profiler marker reference](https://docs.unity3d.com/6000.0/Documentation/Manual/profiler-markers.html)
- [Frame Timing Manager](https://docs.unity3d.com/6000.0/Documentation/Manual/frame-timing-manager.html)
- [ProfilerMarker API](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/Unity.Profiling.ProfilerMarker.html)
