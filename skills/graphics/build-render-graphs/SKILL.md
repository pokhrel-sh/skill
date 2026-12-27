---
name: build-render-graphs
description: Build a render graph that derives pass order, culling, barriers and transient memory aliasing from declared reads and writes. Use when adding a pass means hand-editing barriers, when render target memory grows with each effect, or when an aliased texture shows garbage from another pass. Not for hand-written Vulkan sync rules; see synchronize-vulkan-barriers-and-queues.
license: MIT
metadata:
  subcategory: pipelines
  technologies: vulkan, direct3d 12, metal, c++
  stage: design
  level: staff
  environment: any
  tools: renderdoc, graphviz
  outputs: pass declaration api, graph compiler, graph visualisation
  related: synchronize-vulkan-barriers-and-queues, structure-vulkan-renderer, manage-gpu-memory-and-streaming, implement-post-processing-stack
  version: '1.0'
  provenance: original
---

# Build render graphs

End state: passes declare resources, the compiler produces the barriers and aliasing, and a developer can see why a pass ran, was culled or shares memory.

## Discover

- List the current passes with their inputs, outputs and hand-written barriers. This becomes the acceptance test: the graph must reproduce the same image and no more barriers than the original.
- Measure render target memory now, to know what aliasing could save. Under about ten passes, a manual list with a helper for transitions is usually cheaper to own.

## Workflow

1. **Split setup from execution.** Setup callbacks declare virtual resources and usages. Execution callbacks receive resolved handles. Forbid access to anything undeclared by making the lookup fail loudly in debug builds.
2. **Express usage as intent** ("sampled in fragment", "storage write in compute", "depth read-only"), mapped once to stages, access and layouts per API.
3. **Version on write.** Each write returns a new handle, which makes the order unambiguous and turns a read of stale data into a compile-time graph error.
4. **Cull backwards from roots**: the swapchain image, exported history textures, readbacks and passes flagged as having side effects.
5. **Compute lifetimes** as first and last pass index, then place transients in shared heaps with interval colouring, largest first.
6. **Emit barriers in batches at pass boundaries**, merging consecutive reads into a single transition to a combined read state.
7. **Initialise aliased memory on activation.** Render targets and depth need a discard or clear and an undefined source layout. Stale compression metadata is what causes blocky garbage.
8. **Export a graph dump** in DOT with lifetimes, sizes and cull reasons, one keypress away.
9. **Add async compute last.** It needs explicit queue hints and fences; automatic placement often loses more to synchronisation than it gains.

## Pitfalls

- Aliasing across queues is unsafe unless lifetimes are extended to the fence. Ordering by pass index is meaningless when two queues overlap.
- Temporal history is not transient. Swap two imported textures, and define the first-frame and resize contents.
- Lambdas that capture setup-time references execute after those locals are gone. Copy pass data into graph-owned storage.
- A pass culled because its only consumer is a debug view makes the overlay go black. Mark the view as a root while it is active.
- Rebuilding allocations every frame hides cost. Hash the declared graph and reuse the compiled result while the hash is unchanged.
- Conditional passes change lifetimes, so an aliasing bug may appear only with one quality setting.

## Verify

- Provide a switch that disables aliasing and one that forces full barriers. Render every quality preset with each and diff the images: a difference identifies the subsystem at fault.
- Run API validation with synchronization checks over all presets, since feature toggles produce different graphs.
- Fill newly activated transients with magenta in a debug mode. Any magenta in the final frame is a read before write.
- Compare transient heap size with the sum of individual sizes, and confirm in RenderDoc that the pass list equals the DOT dump.

## References

- [FrameGraph: extensible rendering architecture in Frostbite](https://www.gdcvault.com/play/1024612/FrameGraph-Extensible-Rendering-Architecture-in)
- [Render graphs and Vulkan: a deep dive](https://themaister.net/blog/2017/08/15/render-graphs-and-vulkan-a-deep-dive/)
- [D3D12 memory aliasing and data inheritance](https://learn.microsoft.com/en-us/windows/win32/direct3d12/memory-aliasing-and-data-inheritance)
