---
name: optimize-for-tile-based-mobile-gpus
description: Restructure rendering for tile-based GPUs such as Mali, Adreno, PowerVR and Apple by cutting external bandwidth, merging passes and choosing load and store operations. Use when a renderer that is fast on desktop crawls on phones, devices heat up and throttle, or MSAA and post effects cost far more than expected.
license: MIT
metadata:
  subcategory: diagnosis
  technologies: vulkan, metal, opengl es, glsl
  stage: optimize
  level: senior
  environment: android, ios
  tools: android gpu inspector, arm performance studio, snapdragon profiler, xcode
  outputs: pass structure, load and store table, bandwidth and thermal measurements
  related: build-metal-renderer, profile-gpu-frames, optimize-games-for-low-end-hardware, reduce-mobile-battery-drain, choose-antialiasing-techniques
  version: '1.0'
  provenance: original
---

# Optimize for tile-based mobile GPUs

End state: attachments stay in tile memory unless something later reads them, and the game holds its frame rate after ten or more minutes, not only at launch.

## Discover

- List every render pass with its attachments, load and store operations, and whether each result is sampled later. This table exposes most of the waste.
- Measure external memory bytes per frame with the vendor's counters. Bandwidth costs energy, energy becomes heat, and heat becomes throttling.

## Workflow

1. **Set operations deliberately**: `LOAD_OP_CLEAR` or `DONT_CARE` at the start, and `STORE_OP_DONT_CARE` for depth and MSAA colour. A needless load and store of a 1440p RGBA8 target moves about 29 MB each frame, or 1.8 GB every second at 60 Hz.
2. **Back transient attachments with no memory**: `TRANSIENT_ATTACHMENT` usage with `LAZILY_ALLOCATED` memory in Vulkan, `.memoryless` in Metal.
3. **Merge passes that read the same pixel.** Deferred lighting and tone mapping can read the current tile through input attachments and subpasses, `dynamicRenderingLocalRead` (core in Vulkan 1.4), or programmable blending in Metal. Any effect that samples **neighbouring** pixels ends the merge.
4. **Resolve MSAA in the pass** through resolve attachments. A separate `vkCmdResolveImage` writes all samples to memory first.
5. **Narrow barriers.** Vertex and tiling work can overlap the previous pass's fragment work. A fragment-to-vertex or all-commands dependency creates a bubble; use fragment-to-fragment where possible.
6. **Reduce geometry cost.** Every vertex is binned before shading. Use LODs, and put positions in their own vertex stream so binning reads little else.
7. **Lower precision** with `mediump` or 16-bit types for colour maths, then check the compiler's report:

   ```bash
   malioc --core Mali-G78 shading.frag
   ```

8. **Use ASTC textures** with mipmaps, and render at a scaled resolution with UI at native.

## Pitfalls

- Clearing inside a pass with `vkCmdClearAttachments` or a full-screen quad does not avoid the load. Only the load operation does.
- `discard`, depth writes in the shader and blending defeat hidden-surface removal on Apple and PowerVR and early rejection on others. Draw such geometry after opaque.
- A depth prepass usually costs more than it saves here, since it doubles binning.
- Storage image usage or a mutable format can disable framebuffer compression on some GPUs. Request only the usages needed.
- Too much geometry can overflow the tiler's buffer and split the pass, with loads and stores you did not ask for.
- Emulators and desktop GPUs show none of these costs.

## Verify

- Check in a frame profiler that the count of render passes and stored attachments equals the plan.
- Record external bytes per frame and GPU cycles before and after, at a fixed camera.
- Play for 15 minutes at room temperature with the case on, logging frame time, clock and temperature. Compare the last minute with the first.
- Compare screenshots between Mali, Adreno and Apple devices. Undefined content from `DONT_CARE` appears as blocks or noise on only some of them.

## References

- [Vulkan samples: render passes and load/store operations](https://docs.vulkan.org/samples/latest/samples/performance/render_passes/README.html)
- [Vulkan samples: subpasses](https://docs.vulkan.org/samples/latest/samples/performance/subpasses/README.html)
- [Tailor your apps for Apple GPUs and tile-based deferred rendering](https://developer.apple.com/documentation/metal/tailor-your-apps-for-apple-gpus-and-tile-based-deferred-rendering)
- [Android GPU Inspector](https://developer.android.com/agi)
