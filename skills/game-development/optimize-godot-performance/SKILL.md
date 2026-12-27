---
name: optimize-godot-performance
description: Diagnose and fix low frame rate, stutter and physics slowdown in Godot 4 games, for scripts, rendering and physics. Use when a Godot game drops below target FPS, hitches the first time an effect appears, runs in slow motion under load, or struggles with thousands of nodes or bullets. Not for writing the native module itself; see extend-godot-with-gdextension.
license: MIT
metadata:
  subcategory: godot
  technologies: godot, gdscript, csharp
  stage: optimize
  level: mid
  environment: godot editor, exported build
  tools: godot profiler, visual profiler, monitors
  outputs: bottleneck diagnosis, targeted fixes, before and after timings
  related: structure-godot-scenes-and-signals, extend-godot-with-gdextension, reduce-draw-calls-and-overdraw, eliminate-game-frame-hitches, optimize-games-for-low-end-hardware
  version: '1.0'
  provenance: original
---

# Optimize Godot performance

End state: the slow part is identified as script, physics, render CPU or GPU before anything is changed, and the exported build holds its target on the weakest supported machine.

## Workflow

1. **Measure an exported release build** with vsync off:

   ```bash
   "$GAME_BIN" --disable-vsync --print-fps
   ```

   The editor's debug build runs GDScript with extra checks and debugger traffic.
2. **Split the frame** in the editor. The Profiler must be started by hand; switch it from *Inclusive* to *Self*, or callers hide the real culprit. The Visual Profiler shows CPU and GPU time per render pass.
3. **Shrink the window to a quarter.** If FPS leaps, the limit is pixels: overdraw, screen effects, shadow resolution, resolution scale. If not, it is CPU or geometry.
4. **Apply the matching fix** from the table.
5. **Time suspicious code directly** with `Time.get_ticks_usec()`, since time spent waiting on engine servers may not appear in the script profiler.
6. **Go native last**, once the algorithm is right and the hot loop is isolated.

## Decisions

| Symptom | Fix |
|---|---|
| Thousands of `_process` callbacks | One manager iterating arrays; `set_process(false)` when idle; `VisibleOnScreenEnabler2D/3D` |
| Many identical meshes | `MultiMeshInstance3D`, split into regions, because culling is all-or-nothing per MultiMesh |
| Thousands of bullets | `RenderingServer` and `PhysicsServer2D` calls directly, with no nodes |
| Script math is hot | Static types throughout, which select faster opcodes; packed arrays such as `PackedVector2Array` |
| Physics cost grows quadratically | Narrow collision masks; stop enemies from colliding with one another; simple shapes, not trimeshes, for movers |
| Hitch when an effect first appears | Pipeline compilation, see below |

**First-use hitches (4.4+, Forward+ and Mobile).** Watch the pipeline compilation monitors. *Draw* compilations stutter during play; *Surface* ones move the cost to scene load. Instance the effect once, hidden behind a loading screen, so it is detected early. The Compatibility renderer has no ubershaders, so there you must actually display each material for a frame.

## Pitfalls

- **Slow motion, not low FPS.** The engine runs at most 8 physics steps per rendered frame by default. At 60 ticks and under 7.5 FPS, game time falls behind real time, and raising the limit makes the overload worse.
- **Automatic instancing is Forward+ only.** A scene tuned on desktop can multiply its draw calls on Mobile or Compatibility. Profile with the shipping renderer.
- **Enabling physics interpolation without resets** makes teleported objects streak across the screen. Call `reset_physics_interpolation()` after repositioning.
- **C# marshalling.** Passing a string literal to `Input.IsActionPressed("jump")` every frame converts it to a `StringName` each time. Cache it in a static field.
- **`get_nodes_in_group` or `find_child` per frame** builds arrays and walks the tree. Keep references.
- **Hiding a node does not stop its `_process`** or its physics.

## Verify

- Average and 99th-percentile frame time on the lowest target device, before and after, on a recorded route.
- Self time of the fixed function drops, and the total follows it. If only the function moved, the frame was limited elsewhere.
- Clear the shader cache, relaunch and trigger every effect; the Draw pipeline monitor stays near zero during gameplay.
- Watch the result for instances that pop out at screen edges, which means a wrong MultiMesh AABB.

## References

- [CPU optimization](https://docs.godotengine.org/en/stable/tutorials/performance/cpu_optimization.html)
- [Using MultiMesh](https://docs.godotengine.org/en/stable/tutorials/performance/using_multimesh.html)
- [Reducing stutter from pipeline compilations](https://docs.godotengine.org/en/stable/tutorials/performance/pipeline_compilations.html)
- [Performance monitors](https://docs.godotengine.org/en/stable/classes/class_performance.html)
