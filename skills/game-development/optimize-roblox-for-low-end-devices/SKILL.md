---
name: optimize-roblox-for-low-end-devices
description: Make a Roblox experience run on cheap phones by using instance streaming, cutting draw calls and memory, and reading the MicroProfiler on the device. Use when mobile players crash or disconnect on join, FPS drops in crowded areas, client memory grows during long sessions, or scripts break with nil parts after enabling StreamingEnabled. Not for exploit prevention; see build-roblox-experiences-securely.
license: MIT
metadata:
  subcategory: other-engines
  technologies: roblox, luau
  stage: optimize
  level: mid
  environment: roblox studio, mobile devices
  tools: microprofiler, developer console, performance dashboard
  outputs: baseline device measurements, streaming configuration, optimised map and scripts
  related: build-roblox-experiences-securely, optimize-games-for-low-end-hardware, set-game-frame-and-memory-budgets, optimize-for-tile-based-mobile-gpus
  version: '1.0'
  provenance: original
---

# Optimize Roblox for low-end devices

End state: a named baseline phone joins without crashing, holds 30 FPS in the busiest area, and shows flat memory over a 30-minute session.

## Discover

- Use the Performance Dashboard to see client crash rate and memory by device class, then buy or borrow a phone from the worst group. The Studio device emulator checks layout only: Studio runs server and client together, so its memory figures are far too high.
- Read `Workspace.StreamingEnabled` in Studio's Properties. It cannot be set from a script, and places older than the feature often have it off.

## Workflow

1. **Record the baseline on the phone.** Shift+F2 on desktop shows render stats, and F9 opens the Developer Console with memory by category.
2. **Profile over the network.** Turn on MicroProfiler in the phone's Settings menu, then open the address it displays from a computer on the same network. The page holds the most recent 30 frames; append a number such as `/90` for more.
3. **Turn on streaming** with the documented defaults (`StreamingMinRadius` 64, `StreamingTargetRadius` 1024), then:
   - set `StreamOutBehavior` to `Opportunistic`, or parts leave only when memory is already critical;
   - set `ModelStreamingBehavior` to `Improved`;
   - set `StreamingIntegrityMode` to `PauseOutsideLoadedArea` so players do not fall through missing floors.
4. **Fix client scripts for absent parts.** Use `WaitForChild` with a timeout or `CollectionService` instance signals, and set `ModelStreamingMode = Atomic` on models whose scripts need all parts at once.
5. **Cut draw calls** by reusing the same MeshId and texture so instances batch, and by lowering unique materials per area.
6. **Reduce collision and shadow cost.** Small anchored props get `CollisionFidelity = Box`; decoration gets `CanCollide`, `CanTouch` and `CanQuery` off, and `CastShadow` off. Set `RenderFidelity` to `Automatic`.
7. **Thin out Humanoids.** NPCs that only stand can use an `AnimationController`. Disable unused `HumanoidStateType`s on the rest.

## Decisions

| MicroProfiler or console evidence | Act on |
|---|---|
| `physicsStepped`, `worldStep` long | Unanchored parts, precise collision meshes, constraints |
| `updateInvalidatedFastClusters` over 4 ms | Avatars being created or modified; stagger spawning, avoid layered clothing on NPCs |
| `RunService.Heartbeat` or `PreRender` long | Your per-frame scripts; wrap suspects in `debug.profilebegin` and `debug.profileend` |
| `LuaHeap` climbing | Tables or connections that outlive players |
| `InstanceCount` climbing | Instances parented to nil but still referenced |

## Pitfalls

- **Connections on departed players.** The engine does not destroy `Player` and character objects on leave by default, so their connections leak. Enable `Workspace.PlayerCharacterDestroyBehavior`.
- **A streamed-out part is parented to nil, not destroyed.** A cached reference stays valid and silently does nothing, and `ChildRemoved` handlers fire as though it had been deleted.
- **Raising `StreamingMinRadius` to stop pop-in** forces that content onto weak phones first. Raise the target radius instead.
- **Preloading everything** with `ContentProvider:PreloadAsync` defeats streaming and lengthens join. Preload only the first screen's images.
- **Animating `Motor6D.C0` from scripts** replicates and invalidates more than `Motor6D.Transform` does.
- **Automatic quality hides trouble.** The engine lowers graphics level to protect frame rate, so compare at a fixed quality level.

## Verify

- Ten cold joins on the baseline phone with no crash.
- Frame time in the busiest spot at quality level 1, with the server near its player limit.
- Client memory at minutes 2, 15 and 30, with other players joining and leaving throughout.
- Walk and teleport across the whole map on the phone and watch for missing floors, late pop-in and scripts that stopped.

## References

- [Improve performance](https://create.roblox.com/docs/performance-optimization/improve)
- [Instance streaming](https://create.roblox.com/docs/workspace/streaming)
- [MicroProfiler](https://create.roblox.com/docs/performance-optimization/microprofiler)
