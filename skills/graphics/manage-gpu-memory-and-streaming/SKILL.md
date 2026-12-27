---
name: manage-gpu-memory-and-streaming
description: Budget, allocate and stream GPU memory so textures and meshes fit without hitches or eviction. Use when VRAM runs over budget, frame time collapses after several minutes, textures stay blurry or pop, allocations fail with VK_ERROR_OUT_OF_DEVICE_MEMORY or E_OUTOFMEMORY, or uploads cause spikes. For shrinking texture files see compress-gltf-textures-with-ktx2.
license: MIT
metadata:
  subcategory: compute
  technologies: vulkan, direct3d 12, metal, vma, d3d12ma
  stage: optimize
  level: senior
  environment: any
  tools: gpu profiler, vma statistics
  outputs: memory budget table, upload path, streaming policy
  related: compress-gltf-textures-with-ktx2, eliminate-game-frame-hitches, set-game-frame-and-memory-budgets, build-render-graphs, optimize-unity-addressable-asset-memory
  version: '1.0'
  provenance: original
---

# Manage GPU memory and streaming

End state: usage stays under the operating system's current budget on the smallest supported card, uploads never block a frame, and visible texels arrive before players notice.

## Discover

- Query the **budget**, not the card's size: `VK_EXT_memory_budget` or `IDXGIAdapter3::QueryVideoMemoryInfo`. It changes as other programs start. Exceeding it does not fail on Windows; memory is paged over the bus, and frame time triples.
- Break usage into render targets, textures, geometry, acceleration structures and staging. Render targets are often a surprise at 4K.

## Workflow

1. **Compute sizes by hand first.** A 4096x4096 texture with mips takes 85 MiB as RGBA8 and 21 MiB as BC7. One uncompressed import can outweigh a level's meshes.
2. **Suballocate** from large blocks (VMA or D3D12MA) and give large render targets dedicated allocations.
3. **Choose the memory type by access:**

   | Use | Type |
   |---|---|
   | Static GPU data | device local, filled by a copy |
   | Per-frame constants | upload memory, or device-local host-visible when available |
   | Readback | cached host memory |

   Resizable BAR exposes all device memory to the CPU, through `D3D12_HEAP_TYPE_GPU_UPLOAD` in D3D12. Check support and keep a staging fallback.
4. **Stage through a ring buffer** with a per-frame byte cap, recycled by fence value. Use the transfer queue for large streaming copies.
5. **Drive texture streaming by need**: estimate the required mip from texel density and distance on the CPU, or write sampler feedback from the GPU for accuracy.
6. **Always keep a resident tail**, for example mips of 64x64 and below, so that nothing is ever untextured.
7. **Evict with hysteresis.** Unload the least recently needed only above a high-water mark, stopping at a lower one, and clamp the minimum LOD in the sampler or view before dropping a mip.
8. **React to budget changes** by lowering the streaming pool, then the quality level.

## Pitfalls

- Reading from write-combined mapped memory is dozens of times slower than writing. A `memcpy` out of an upload buffer, or a struct updated in place, shows as an unexplained CPU spike.
- Freeing a texture still referenced by a frame in flight looks like random corruption. Delay by fence.
- Creating a new texture for each mip change fragments the heap. Use fixed size classes, or sparse and reserved resources.
- Aliasing linear and optimal resources in one Vulkan block must respect `bufferImageGranularity`.
- Integrated GPUs and phones share memory with the CPU, so a VRAM setting based on "dedicated memory" reports almost nothing.
- Memory leaks in resize paths show only after many mode changes.

## Verify

- Play a scripted route for 30 minutes on the smallest card, logging usage against budget each second. The line must be flat and under it.
- Allocate a large dummy buffer to simulate another application and check that quality falls instead of frame rate.
- Overlay requested minus resident mip as colours. Turn the camera 180 degrees and time how long until it clears.
- Compare a fully resident screenshot with the streamed one after settling. They should match.
- Correlate upload bytes per frame with frame time; spikes should not line up.

## References

- [Vulkan Memory Allocator](https://gpuopen.com/vulkan-memory-allocator/)
- [D3D12 GPU upload heaps](https://microsoft.github.io/DirectX-Specs/d3d/D3D12GPUUploadHeaps.html)
- [QueryVideoMemoryInfo](https://learn.microsoft.com/en-us/windows/win32/api/dxgi1_4/nf-dxgi1_4-idxgiadapter3-queryvideomemoryinfo)
- [Sampler feedback specification](https://microsoft.github.io/DirectX-Specs/d3d/SamplerFeedback.html)
