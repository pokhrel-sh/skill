---
name: profile-unreal-with-insights
description: Capture and read Unreal Insights traces to find what limits an Unreal frame, load or hitch. Use when stat unit shows a slow Game, Draw, RHIT or GPU time, when a packaged build stutters, or when someone asks how to profile a UE5 cooked build rather than the editor. Not for authoring fixes to Blueprint cost; see balance-unreal-blueprints-and-cpp.
license: MIT
metadata:
  subcategory: unreal
  technologies: unreal engine, unreal insights, cpp
  stage: debug
  level: mid
  environment: windows, consoles, packaged build
  tools: unreal insights, stat commands
  outputs: utrace captures, bottleneck diagnosis, instrumented scopes
  related: balance-unreal-blueprints-and-cpp, eliminate-game-frame-hitches, profile-gpu-frames, set-game-frame-and-memory-budgets
  version: '1.0'
  provenance: original
---

# Profile Unreal with Insights

End state: a trace from a packaged build that identifies the limiting thread, the named scopes responsible, and a bookmark-aligned capture to repeat after the fix.

## Workflow

1. **Get a one-line answer first.** In a packaged Development or Test build run `stat unit`. Frame time tracks the largest of Game, Draw, RHIT and GPU. Remove caps with `t.MaxFPS 0` and `r.VSync 0`, or every number converges on the refresh interval.
2. **Test for GPU limits**: set `r.ScreenPercentage 50`. A large drop in frame time means pixel cost.
3. **Record a trace** with the channels the question needs:

   ```bash
   "$GAME_EXE" -trace=default,contextswitch,loadtime -statnamedevents -tracefile="$OUT_DIR/run1.utrace"
   ```

   The default set covers Cpu, Gpu, Frame, Log and Bookmark. `-statnamedevents` adds Blueprint and stat scopes, at a visible CPU cost.
4. **Mark the route.** Emit `TRACE_BOOKMARK(TEXT("BossSpawn"))`, or run `Trace.Bookmark BossSpawn`, so that two captures can be aligned.
5. **Open the trace in Timing Insights**, click a slow bar in the Frames panel and follow the *critical* thread. If the game thread is waiting, jump to the thread it waits for.
6. **Sort Timers by exclusive time** over a selected range, then open Callers and Callees. Inclusive time always ranks `FEngineLoop::Tick` first and tells you nothing.
7. **Add scopes to anonymous gaps** with `TRACE_CPUPROFILER_EVENT_SCOPE(MySystem_Update)` and capture again.

## Decisions

| Question | Channel or option |
|---|---|
| Why is a thread idle or preempted? | `contextswitch`; on Windows the game must run as administrator |
| What stalls when streaming? | `loadtime`, `file` |
| Who allocated this memory? | `-trace=default,memory`, plus `metadata,assetmetadata` for asset names; it must be on from process start |
| What is replicated? | `-NetTrace=1 -trace=net`, then Networking Insights |
| Long soak or automated comparison | CSV profiler (`csvprofile start`, `csvprofile stop`), which is far lighter than a trace |
| It already happened | `Trace.SnapshotFile` writes the recent in-memory buffer |

## Pitfalls

- **Profiling Play In Editor.** The editor's own ticking, uncooked assets and debug checks distort both ranking and totals.
- **The game thread shows long waits.** Labels such as a frame sync or wait for tasks are symptoms; the cost sits on the render or RHI thread at the same moment.
- **Instrumentation overhead.** Thousands of tiny scopes per frame inflate their parent. Compare totals with `-statnamedevents` off before claiming a saving.
- **Shipping builds do not trace by default.** Use Test configuration for numbers closest to release.
- **Hitches vanish on the second run** because pipeline caches are warm. Clear the driver and PSO caches before capturing first-run stutter.
- **Different Insights and engine versions.** Use the Insights build from the same engine as the game or newer.

## Verify

- The report names the thread, the scope, its milliseconds and the frame budget.
- Re-record the identical route after the change. The scope shrank *and* the frame's critical path is shorter.
- Compare medians across several hundred frames between bookmarks, plus the count of frames over budget.
- View the same camera positions before and after for missing effects, LOD changes or shadows.

## References

- [Unreal Insights](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-insights-in-unreal-engine)
- [Trace channels and options reference](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-insights-reference-in-unreal-engine-5)
- [Memory Insights](https://dev.epicgames.com/documentation/en-us/unreal-engine/memory-insights-in-unreal-engine)
- [Developer guide to tracing](https://dev.epicgames.com/documentation/en-us/unreal-engine/developer-guide-to-tracing-in-unreal-engine)
