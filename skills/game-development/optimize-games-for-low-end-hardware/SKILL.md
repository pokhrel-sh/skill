---
name: optimize-games-for-low-end-hardware
description: Make a game playable on integrated GPUs, old phones and handhelds by finding the true limit, building scalable settings and holding performance when hot. Use when laptops with integrated graphics get 15 FPS, lowering quality settings changes nothing, phones start smooth and slow down after ten minutes, or reviews mention weak PCs. Not for setting targets; see set-game-frame-and-memory-budgets.
license: MIT
metadata:
  subcategory: production
  technologies: unity, unreal engine, godot, android
  stage: optimize
  level: senior
  environment: any
  tools: gpu profiler, low-end test devices
  outputs: quality tiers, bottleneck report, thermal soak results
  related: set-game-frame-and-memory-budgets, optimize-for-tile-based-mobile-gpus, reduce-draw-calls-and-overdraw, integrate-temporal-upscalers, eliminate-game-frame-hitches
  version: '1.0'
  provenance: original
---

# Optimize games for low-end hardware

End state: the lowest preset holds its frame rate on a named, purchasable weak device after 30 minutes of play, still reads clearly, and is selected automatically on such machines.

## Workflow

1. **Buy the device.** Choose from your store's hardware survey, not from what is lying around. A fast desktop with settings turned down has ten times the memory bandwidth, and it will not reproduce the problem.
2. **Classify the limit in two minutes:**

   | Test | Result | Meaning |
   |---|---|---|
   | Render at 50% resolution scale | Much faster | Pixel cost: fill, bandwidth, post-processing |
   | Same | No change | CPU, or vertex work |
   | Stare at the sky | Fast | Visible content: draw calls, geometry |
   | Same | Still slow | Simulation, scripts, or a fixed full-screen cost |
   | Pause the simulation, keep drawing | Fast | Gameplay CPU |

3. **Pixel-bound**: lower the internal resolution before anything else, with an upscaler and the UI at native. Then remove full-screen passes one at a time (ambient occlusion, reflections, volumetrics, motion blur, depth of field) and record the saving of each.
4. **CPU-bound**: fewer draws and skinned characters, shorter shadow distance (every caster is drawn again), lower update rates for distant AI and animation, smaller crowds. *Graphics presets do not usually touch any of these*, so "Low" does nothing for such players.
5. **Memory-bound**: drop the top texture mip. Integrated GPUs share system RAM, so a texture budget competes with the game itself on an 8 GB laptop, and overflow appears as hitches rather than as low FPS.
6. **Create tiers by measurement**: each option states its cost on the weak device. An option worth under 0.2 ms does not belong in the menu.
7. **Choose the tier at first start** with a short benchmark, or by GPU family with a safe fallback for unknown ones.

## Preserve the look

- Bake what does not move: lighting, ambient occlusion and distant scenery cost almost nothing at run time.
- Swap expensive materials for simpler variants rather than removing objects; silhouettes and light direction carry the art style.
- Keep gameplay parity: foliage, fog and shadow distance must not let low settings see hidden players.

## Thermal limits on mobile

- Performance in the first five minutes is a sprint. Test on battery, at room temperature, without a fan and in its case.
- Read thermal headroom through Android's ADPF, and lower resolution or frame rate *before* the system throttles. After throttling starts, recovery takes minutes.
- Offer 30 FPS as a deliberate choice. Unity mobile builds default to 30 unless `Application.targetFrameRate` is set, so an unexplained cap may not be a performance problem at all.

## Pitfalls

- **Optimising shaders on a CPU-bound title**, because the GPU tool has better pictures. Step 2 prevents it.
- **Transparent particles covering the screen** in fights: cheap in the editor, fatal on integrated graphics. Render them at half resolution.
- **Laptop using its weak GPU.** On dual-GPU Windows machines, export `NvOptimusEnablement` and `AmdPowerXpressRequestHighPerformance` from the executable, or ask the user to set the preference.
- **Slow disks and dual-core CPUs** get streaming pop-in that a resolution slider cannot help. Test from a hard disk if you support it.
- **Precision differences**: mobile `half` is really 16-bit, whereas desktop drivers promote it. Bugs show only on the phone.

## Verify

- Log frame times for 30 minutes on the target device; the last five minutes hold the same 99th percentile as the first.
- Put the lowest and highest presets side by side. The lowest looks intentional, and enemies and goals are just as visible.
- Delete the settings file on five different machines and check the automatic choice.
- Change each option live and confirm that it takes effect without a restart, or says that one is needed.

## References

- [Android Dynamic Performance Framework](https://developer.android.com/games/optimize/adpf)
- [Unreal scalability reference](https://dev.epicgames.com/documentation/en-us/unreal-engine/scalability-reference-for-unreal-engine)
- [Unity Application.targetFrameRate](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/application/targetframerate)
