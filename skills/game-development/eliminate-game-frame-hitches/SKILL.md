---
name: eliminate-game-frame-hitches
description: Track down single long frames caused by shader compilation, synchronous loading, garbage collection, spawning or streaming, and prevent each kind. Use when average FPS is high but the game stutters, the first explosion or new area freezes, hitches vanish on the second playthrough, PSO misses are reported, or loading a level pauses the music. Not for a consistently low frame rate; see optimize-games-for-low-end-hardware.
license: MIT
metadata:
  subcategory: production
  technologies: unity, unreal engine, godot, direct3d 12, vulkan
  stage: debug
  level: senior
  environment: any
  tools: engine profiler, frame time capture
  outputs: hitch log, cause table, warm-up steps, first-run test
  related: eliminate-unity-gc-allocations, manage-shader-permutations, profile-unreal-with-insights, set-game-frame-and-memory-budgets, manage-gpu-memory-and-streaming
  version: '1.0'
  provenance: original
---

# Eliminate game frame hitches

End state: a first launch on a clean machine has no gameplay frame longer than twice the target, and each remaining spike in the log has a named cause.

## Workflow

1. **Reproduce the first run.** Developer machines hide shader hitches because the driver has cached every pipeline. In Unreal pass `-clearPSODriverCache` on every test; elsewhere delete the driver's shader cache and the game's own, or use a fresh machine. "It only happened once" is the signature of this category.
2. **Capture hitches automatically.** When a frame exceeds twice the median, write frame number, position, map, recent spawns and loads, plus the profiler's ring buffer. Manual captures miss them.
3. **Classify by what the thread was doing:**

   | On the long frame | Cause | Remedy |
   |---|---|---|
   | Pipeline or shader creation | Compiled at first use | Precache, warm up in loading |
   | File read or object deserialisation | Synchronous load through a hard reference | Load ahead asynchronously |
   | Collector | Too much garbage, or a full collection | Allocate less, collect during fades |
   | Many constructors and `Awake`/`BeginPlay` | Spawning in one frame | Pool; spread over frames |
   | Physics creation | Collider cooking at run time | Bake it at build time |
   | GPU upload | Large textures or meshes at once | Smaller time slices, smaller mips first |
   | Nothing, thread waiting | OS, driver, antivirus or overlay | Compare on a second machine |

4. **Fix the category, not the instance.** One preloaded explosion leaves the other forty.

## Shader compilation by engine

- **Unreal 5**: PSO precaching is on by default. Set `r.PSOPrecache.Validation=2` and use `stat PSOPrecache` to list the misses. Hold the loading screen until outstanding compiles reach zero. Global compute and custom passes are typical leftovers.
- **Unity 6**: record a `GraphicsStateCollection` during play on each graphics API, then `WarmUp` it behind the loading screen. The older `ShaderVariantCollection` lacks the render state that Direct3D 12, Vulkan and Metal need, so it leaves hitches.
- **Godot 4.4 and later**: pipelines are precompiled with ubershaders in Forward+ and Mobile. The Compatibility renderer has no such mechanism, so show each effect once in front of the camera behind a cover.

## Loading without a freeze

- Unity's `allowSceneActivation = false` holds progress at 0.9. The remaining work, all `Awake` calls included, then happens in *one* frame. Keep scenes light on activation, or enable groups of objects over several frames.
- Preload by *intent*: at the door handle, not in the room.
- Raise upload budgets behind a loading screen (Unity `asyncUploadTimeSlice`, 1 to 33 ms) and lower them again for play.

## Pitfalls

- **Average and 1% low hide single spikes.** Record the longest frame per minute and the count above 50 ms.
- **Warm-up with the wrong state.** A pipeline depends on render target format, vertex layout and sample count; an effect drawn to a different target does not help.
- **Pooling that grows on demand** hitches in the biggest fight. Size pools from the recorded maximum.
- **Logging, screenshots and autosave** on the main thread. Snapshot the state, then write from a worker.
- **Profiler overhead** creates its own spikes in deep modes. Confirm using plain timestamps.

## Verify

- Run a scripted route three times from cleared caches, and three times warm. The two hitch counts are close.
- Repeat on another GPU vendor and with a CPU restricted to four or six cores, where background compilation competes with the game.
- Watch the frame-time graph while entering each new area and using each ability for the first time.
- After each driver or engine update, repeat the cold run, since caches are invalid again.

## References

- [Unreal PSO precaching](https://dev.epicgames.com/documentation/en-us/unreal-engine/pso-precaching-for-unreal-engine)
- [Unity GraphicsStateCollection](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/experimental/rendering/graphicsstatecollection)
- [Godot: reducing pipeline compilation stutter](https://docs.godotengine.org/en/stable/tutorials/performance/pipeline_compilations.html)
- [Unity allowSceneActivation](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/asyncoperation/allowsceneactivation)
