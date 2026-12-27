---
name: build-metal-renderer
description: Build a Metal or Metal 4 renderer with correct frame pacing, residency, synchronization and tile-memory use on Apple GPUs. Use when porting to macOS, iOS or visionOS, when nextDrawable blocks or returns nil, when resources turn black after adopting MTL4CommandQueue, or when enabling Metal API validation outside Xcode.
license: MIT
metadata:
  subcategory: apis
  technologies: metal, swift, objective-c
  stage: implement
  level: senior
  environment: macos, ios
  tools: xcode metal debugger, instruments, metal performance hud
  outputs: metal frame loop, residency and barrier scheme, pass descriptors
  related: optimize-for-tile-based-mobile-gpus, manage-gpu-memory-and-streaming, integrate-temporal-upscalers, build-visionos-applications
  version: '1.0'
  provenance: original
---

# Build a Metal renderer

End state: a steady frame loop that holds drawables briefly, keeps transient attachments in tile memory, and declares every residency and dependency the chosen API generation requires.

## Decisions

| | Metal 4 (`MTL4CommandQueue`) | Earlier API (`MTLCommandQueue`) |
|---|---|---|
| Choose when | `device.supportsFamily(.metal4)` and you control the minimum OS | Older OS or GPU support is needed |
| Hazards | Yours. `hazardTrackingMode` has no effect | Tracked automatically for directly bound resources |
| Residency | `MTLResidencySet` only | `useResource`, `useHeap` or residency sets |
| Retention | Command buffers do not retain resources | Retained by default |
| Binding | `MTL4ArgumentTable` | `setBuffer`, `setTexture`, argument buffers |

Both can coexist, joined by `MTLEvent`, so migrate one pass at a time.

## Workflow

1. **Keep three frames in flight**, each with its own constants buffer and, on Metal 4, its own `MTL4CommandAllocator`. Reset an allocator only when that frame's GPU work has completed.
2. **Acquire the drawable last.** Encode offscreen passes first, then call `nextDrawable()` just before the pass that writes it. The layer has only two or three drawables; the call blocks when none is free and by default gives up with nil after about a second.
3. **Set load and store actions for every attachment.** Depth, MSAA colour and G-buffer targets not read later get `.dontCare` store and `.memoryless` storage, which allocates no system memory on Apple GPUs.
4. **Populate residency** on Metal 4: add allocations to a set, call `commit()` on the set, then attach it to the queue. Forgetting that `commit()` leaves the resources non-resident, so reads come back black or the command buffer faults. Add the layer's own `residencySet` for drawables.
5. **Synchronise with the smallest scope that works**: intrapass barrier, fence, queue barrier, event, shared event. `MTL4ComputeCommandEncoder` runs its dispatches concurrently, so consecutive dependent dispatches need a barrier that the older serial encoder gave you free.
6. **Bracket presentation on Metal 4** with `waitForDrawable` before the commit and `signalDrawable` after it, then present.
7. **Use `half`** in fragment code for colours and normals. Apple GPUs have native 16-bit registers, which lowers register pressure.

## Pitfalls

- Heap resources default to `untracked` even on the older API. Moving a texture into an `MTLHeap` removes the automatic synchronisation it used to have.
- Without an `autoreleasepool` around the frame body, drawables stay retained and the loop stalls once the pool is empty.
- Frame capture outside Xcode needs `MetalCaptureEnabled` in Info.plist, or `MTL_CAPTURE_ENABLED=1` on macOS 14 and later.
- Splitting one render pass to insert a blit forces every attachment to be stored and reloaded.

## Verify

```bash
MTL_DEBUG_LAYER=1 MTL_SHADER_VALIDATION=1 MTL_HUD_ENABLED=1 ./MyApp.app/Contents/MacOS/MyApp
```

- The command above runs a full scene with no assertion. Any API misuse aborts the process by default.
- Open a GPU capture in Xcode and read the dependency graph. No pass should store an attachment that has no consumer, and thumbnails should match the expected image at every node.
- The HUD's present interval stays flat for a minute. Alternating intervals mean the drawable is held too long.
- Test on a phone as well as a Mac. Memory pressure and thermal limits differ.

## References

- [Understanding the Metal 4 core API](https://developer.apple.com/documentation/metal/understanding-the-metal-4-core-api)
- [Resource synchronization](https://developer.apple.com/documentation/metal/resource-synchronization)
- [Validating your app's Metal API usage](https://developer.apple.com/documentation/xcode/validating-your-apps-metal-api-usage)
