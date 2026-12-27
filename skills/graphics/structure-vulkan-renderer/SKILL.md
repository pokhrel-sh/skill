---
name: structure-vulkan-renderer
description: Lay out a Vulkan renderer's frame loop, per-frame resources, descriptors, memory and object lifetimes so it survives resize, multithreading and validation. Use when starting a Vulkan engine, when the app hangs after a window resize, or when validation says a VkSemaphore "may still be in use by VkSwapchainKHR". Not for individual barriers; see synchronize-vulkan-barriers-and-queues.
license: MIT
metadata:
  subcategory: apis
  technologies: vulkan, vma, c++, rust
  stage: design
  level: senior
  environment: any
  tools: vulkan validation layers, renderdoc
  outputs: frame loop, resource lifetime scheme, descriptor layout
  related: synchronize-vulkan-barriers-and-queues, build-render-graphs, manage-gpu-memory-and-streaming, debug-frames-with-renderdoc
  version: '1.0'
  provenance: original
---

# Structure a Vulkan renderer

End state: a frame loop with two or three frames in flight, no object destroyed while the GPU can still read it, one descriptor strategy for every pass, and a resize path that never deadlocks.

## Discover

- Print the device's `apiVersion` and enabled features. Dynamic rendering and synchronization2 are core in 1.3, descriptor indexing and timeline semaphores in 1.2. Supporting only 1.3+ removes render pass and framebuffer objects entirely.
- Find where objects are destroyed. `vkDeviceWaitIdle` scattered through the code means lifetimes are not tracked.

## Workflow

1. **Index resources by the right counter.** This is the most common structural bug:

   | Resource | One per |
   |---|---|
   | Command pools, frame fence, acquire semaphore, upload ring | frame in flight |
   | Semaphore that `vkQueuePresentKHR` waits on | **swapchain image**, indexed by the acquired image |

   A frame fence says nothing about whether presentation has finished with its semaphore. SDK 1.4.313 and later report the misuse as `VUID-vkQueueSubmit-pSignalSemaphores-00067`.
2. **Order the acquire path**: wait on the frame fence, acquire, and reset the fence only after acquire succeeds. Resetting first and then returning early on `VK_ERROR_OUT_OF_DATE_KHR` leaves the fence unsignalled forever, and the next wait hangs.
3. **Give each thread its own `VkCommandPool` per frame** and recycle with `vkResetCommandPool`. Pools are externally synchronised, so sharing one across threads is a race even if the command buffers differ.
4. **Pick one binding model.** A global bindless set (descriptor indexing, update-after-bind, partially bound) plus buffer device addresses and a push constant block scales best. Budget 128 bytes of push constants; 256 is guaranteed only from Vulkan 1.4.
5. **Queue destruction** into a list tagged with the timeline semaphore value of the last submission that used the object. Drain entries whose value has been reached.
6. **Allocate through VMA** with `VMA_MEMORY_USAGE_AUTO`. Implementations need only allow 4096 live `vkAllocateMemory` allocations.
7. **Persist a `VkPipelineCache`** and build pipelines on worker threads before they are first drawn.

## Pitfalls

- `VK_SUBOPTIMAL_KHR` is a success code. The acquire semaphore will be signalled, so render and present that frame, then recreate.
- Destroying the old swapchain straight after recreation races with presentation. Enable `VK_KHR_swapchain_maintenance1` for a present fence, or keep the old one until several newer frames have completed.
- Vulkan clip space has Y down and depth 0 to 1. Use a negative-height viewport (core since 1.1) and `GLM_FORCE_DEPTH_ZERO_TO_ONE`, rather than flipping the projection, which also reverses winding.
- A window minimised on Windows reports a 0x0 extent, for which no swapchain can be created. Skip rendering until it changes.
- `nonuniformEXT` is required when a bindless index varies within a draw. Missing it looks correct on some vendors and gives blocky wrong textures on others.

## Verify

- Drag-resize for 30 seconds, minimise, restore and switch monitors with core and synchronization validation enabled. The log stays empty.
- Set frames in flight to 1, 2 and 3. The picture is identical; differences mean a per-frame resource is shared.
- Capture one frame in RenderDoc and check that every pass and resource has a debug name and that no pass writes a target nobody reads.
- Exit during loading. There are no leaked-object reports from `vkDestroyDevice`.

## References

- [Swapchain semaphore reuse](https://docs.vulkan.org/guide/latest/swapchain_semaphore_reuse.html)
- [Vulkan Memory Allocator](https://gpuopen.com/vulkan-memory-allocator/)
- [Vulkan specification: required limits](https://docs.vulkan.org/spec/latest/chapters/limits.html)
