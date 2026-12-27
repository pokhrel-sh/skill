---
name: synchronize-vulkan-barriers-and-queues
description: Write correct, minimal Vulkan barriers, layout transitions, semaphores and queue ownership transfers, and prove them with synchronization validation. Use when seeing WRITE_AFTER_READ or READ_AFTER_WRITE hazards, flickering or tile-shaped corruption on one GPU vendor, or when async compute results arrive a frame late. Not for automatic barrier generation; see build-render-graphs.
license: MIT
metadata:
  subcategory: apis
  technologies: vulkan
  stage: implement
  level: senior
  environment: any
  tools: vulkan validation layers, vkconfig, renderdoc
  outputs: barrier table, corrected submissions, clean synchronization validation log
  related: structure-vulkan-renderer, build-render-graphs, debug-frames-with-renderdoc, optimize-for-tile-based-mobile-gpus
  version: '1.0'
  provenance: original
---

# Synchronize Vulkan barriers and queues

End state: each dependency names the exact producer stage and access and the exact consumer stage and access, and a full run under synchronization validation reports nothing.

## Workflow

1. **Turn on synchronization validation**, which is off by default: the "Synchronization Only" preset in Vulkan Configurator, or the `validate_sync` layer setting. Fix core validation errors first, since they cause false trails.
2. **Use `vkCmdPipelineBarrier2` and `vkQueueSubmit2`.** Stage and access sit together per barrier, so a mismatch is visible in review.
3. **Classify the hazard** before writing the barrier:
   - Write then read, or write then write: execution and memory dependency.
   - Read then write: execution dependency only. Set the access masks to zero.
   - Read then read in the same layout: nothing.
   - Any layout change: treat it as a write, even between two reads.
4. **Fill in attachments from their real stages:**

   | Operation | Stage | Access |
   |---|---|---|
   | Colour load, store, blend | `COLOR_ATTACHMENT_OUTPUT` | `COLOR_ATTACHMENT_READ`/`WRITE` |
   | Depth load op | `EARLY_FRAGMENT_TESTS` | read for `LOAD`, write for `CLEAR` |
   | Depth store op | `LATE_FRAGMENT_TESTS` | `DEPTH_STENCIL_ATTACHMENT_WRITE` |

   Use both fragment-test stages for depth. Naming only the early one is the usual cause of shadow maps that flicker.
5. **Chain the acquire semaphore into the first transition.** If the submit waits at `COLOR_ATTACHMENT_OUTPUT`, the barrier from `UNDEFINED` needs that same source stage. With `NONE` or `TOP_OF_PIPE` the transition may run before the image is acquired.
6. **Transfer ownership across queue families twice**: a release barrier on the source queue and an acquire barrier on the destination queue with identical layouts and family indices, ordered by a semaphore. `VK_SHARING_MODE_CONCURRENT` avoids this for buffers at little cost, but can disable compression on images.
7. **Batch** all barriers for a pass boundary into a single `VkDependencyInfo`.

## Decisions

- `VK_KHR_unified_image_layouts` present and enabled: keep images in `GENERAL` nearly everywhere. The extension guarantees it is as efficient. You still need the memory dependencies.
- Cross-queue or CPU ordering: timeline semaphores. Swapchain acquire and present accept only binary ones.
- Overlapping work on one queue: `vkCmdSetEvent2` split barriers, after a profile shows an idle gap.

## Pitfalls

- A fence wait does not make GPU writes visible to the CPU. A readback buffer needs a barrier to `HOST` with `HOST_READ`, plus `vkInvalidateMappedMemoryRanges` on non-coherent memory.
- `UNDEFINED` as the old layout discards contents. On compressing hardware this shows as garbage blocks; elsewhere the old image appears to survive, which hides the bug.
- `ALL_COMMANDS` with `MEMORY_WRITE` is a legitimate bisection tool. If it fixes the artefact, narrow it one side at a time. If it does not, the bug is elsewhere.
- Descriptor-indexed resources can escape validation when the layer cannot tell which entry was accessed. A clean log for a bindless pass is weaker evidence.

## Verify

- Run every scene and quality level under `validate_sync` with the message limit off, on at least two vendors.
- Replace one known-good barrier with nothing. The layer must report it, which proves the setting is active.
- Step through pass outputs in RenderDoc, remembering that replay serialises work and can hide a race seen live.
- Record a GPU timeline before and after. Narrowed barriers should show passes overlapping.

## References

- [Synchronization validation usage](https://github.com/KhronosGroup/Vulkan-ValidationLayers/blob/main/docs/syncval_usage.md)
- [Vulkan synchronization examples](https://github.com/KhronosGroup/Vulkan-Docs/wiki/Synchronization-Examples)
- [VK_KHR_unified_image_layouts](https://docs.vulkan.org/refpages/latest/refpages/source/VK_KHR_unified_image_layouts.html)
