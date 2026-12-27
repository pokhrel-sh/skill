---
name: set-game-frame-and-memory-budgets
description: Turn a target such as 60 FPS on Steam Deck into per-system millisecond and megabyte budgets, measured automatically on real devices. Use when nobody owns performance, the game is always optimised at the end, average FPS looks fine but play stutters, consoles run out of memory late in production, or artists ask how many triangles they may use. Not for fixing one spike; see eliminate-game-frame-hitches.
license: MIT
metadata:
  subcategory: production
  technologies: any, unity, unreal engine, godot
  stage: design
  level: senior
  environment: any
  tools: engine profiler, benchmark scenes, ci
  outputs: budget sheet, benchmark scenes, automated regression report
  related: optimize-games-for-low-end-hardware, eliminate-game-frame-hitches, profile-unity-cpu-and-gpu, profile-unreal-with-insights, automate-game-playtesting
  version: '1.0'
  provenance: original
---

# Set game frame and memory budgets

End state: each system has an owner and a number, the build reports any breach within a day, and the worst scene on the weakest target meets the frame rate with something to spare.

## Workflow

1. **Name targets as device, resolution, frame rate and percentile.** For example "Steam Deck, 1280×800, 60 FPS at the 99th percentile in the harbour battle". An average says nothing about stutter.
2. **Compute the usable frame**, not the nominal one:

   | Target | Frame | Plan for |
   |---|---|---|
   | 60 FPS console or PC | 16.67 ms | about 14 ms |
   | 30 FPS | 33.33 ms | about 29 ms |
   | 120 FPS | 8.33 ms | about 7 ms |
   | Mobile 30 FPS | 33.33 ms | about 22 ms, 65%, so that the chip can cool |
   | Mobile 60 FPS | 16.67 ms | about 11 ms |

   CPU game thread, render thread and GPU run in parallel: each has its *own* complete budget, and the longest decides.
3. **Allocate from measurement.** Profile a representative vertical slice, then divide. Example for a 14 ms game thread: gameplay 3, AI 2, physics 2, animation 2.5, UI 1, audio 0.5, streaming 1, reserve 2.
4. **Budget memory by pool**, on the platform's *available* memory rather than what is on the box: Xbox Series S has 10 GB, of which about 8 GB went to games at launch. Take textures, meshes, animation, audio, code, engine heaps, render targets, and 10% held back until the final months.
5. **Give creators counts they can use**: draw calls, visible triangles, bones, overdraw layers, texture sizes for each category. Derive them from measured cost in your engine.
6. **Build benchmark scenes**: worst fight, densest view, longest traversal, plus a flythrough with fixed seed and camera.
7. **Automate it.** Run nightly on the real devices, store results per commit, and compare the median of several runs. Fail on breaches greater than run-to-run noise; measure that noise first, often 2 to 5%.

## Decisions

- **30 or 60?** Decide before content production. Changing upward later requires halving everything on the CPU, which level-of-detail settings do not touch.
- **GPU overrun** can be absorbed by dynamic resolution. **CPU overrun cannot**, so keep more reserve there.
- **Someone needs more?** They trade with another owner, or cut. If the reserve pays for it, record that as debt.

## Pitfalls

- **Working in FPS.** From 60 to 50 costs 3.3 ms and from 200 to 190 costs 0.26 ms; both look like "10 frames". Only milliseconds add up.
- **Profiling in the editor or a debug build.** Costs shift between systems. Use an optimised build with profiling markers.
- **Vsync on during measurement** rounds up to the next interval and hides small regressions.
- **Cold devices.** Phones and handhelds throttle after 10 to 20 minutes. Take the reading at the end of a soak.
- **Memory measured at level start.** The peak lies in the transition, with old and new content resident together.
- **Fragmentation and driver allocations** do not show in the engine's own counters. Reconcile with the platform tool.

## Verify

- Inject a 1 ms busy loop into AI. The next report names AI and the commit.
- A second person repeats the benchmark on the same device and arrives within the noise figure.
- Play the worst scene by hand on the weakest device, with a frame-time graph on screen. The feel agrees with the numbers.
- Cycle through all levels twice; peak memory on the second pass equals the first.

## References

- [Best practices for profiling game performance (Unity)](https://unity.com/how-to/best-practices-for-profiling-game-performance)
- [Unreal scalability reference](https://dev.epicgames.com/documentation/en-us/unreal-engine/scalability-reference-for-unreal-engine)
- [Unity ProfilerRecorder](https://docs.unity.com/en-us/engine/6000.0/script-reference/unity/profiling/profilerrecorder)
- [Unreal memory and CPU considerations](https://dev.epicgames.com/documentation/en-us/unreal-engine/common-memory-and-cpu-performance-considerations-in-unreal-engine)
