---
name: build-direct3d-12-renderer
description: Build a Direct3D 12 renderer with sane root signatures, bindless heaps, enhanced barriers, flip-model presentation and stutter-free pipeline creation. Use when moving from D3D11, when CreateSwapChainForHwnd rejects an sRGB format, when ResizeBuffers fails with DXGI_ERROR_INVALID_CALL, or when choosing an Agility SDK version. Not for crash forensics; see debug-gpu-crashes-and-device-lost.
license: MIT
metadata:
  subcategory: apis
  technologies: direct3d 12, hlsl, dxgi, dxc
  stage: implement
  level: senior
  environment: windows
  tools: pix, d3d12 debug layer, dxc
  outputs: device and swapchain setup, root signature, barrier layer, pipeline cache
  related: build-render-graphs, manage-shader-permutations, debug-gpu-crashes-and-device-lost, implement-hdr-and-tone-mapping, structure-vulkan-renderer
  version: '1.0'
  provenance: original
---

# Build a Direct3D 12 renderer

End state: a debug-layer-clean renderer with one shader-visible heap, one or two shared root signatures, no pipeline compiled during gameplay, and correct sRGB output.

## Discover

- Decide the Agility SDK version first. It fixes which shader models and headers you can use independently of the Windows build. The executable must export `D3D12SDKVersion` and `D3D12SDKPath`, with `D3D12Core.dll` in that relative folder. If either is wrong the OS copy loads silently and newer `CheckFeatureSupport` queries fail.
- Query `D3D12_FEATURE_D3D12_OPTIONS12` for `EnhancedBarriersSupported` and the resource binding tier before choosing the barrier and binding design.

## Workflow

1. **Create the debug layer before the device.** Set `SetBreakOnSeverity` for corruption and error on the info queue. Add GPU-based validation as a nightly option, not a default, because it is very slow.
2. **Adopt bindless with shader model 6.6** `ResourceDescriptorHeap[]`. Set `CBV_SRV_UAV_HEAP_DIRECTLY_INDEXED` on the root signature, and call `SetDescriptorHeaps` **before** `SetGraphicsRootSignature`. The reverse order is an error with these flags.
3. **Spend the 64-DWORD root signature deliberately**: root constants cost 1 each, root descriptors 2, tables 1. Put the parameters that change most often first and keep it well under 16 DWORDs, because some hardware spills beyond that.
4. **Allocate one heap for the program's lifetime**: up to 1,000,000 CBV/SRV/UAV descriptors and 2,048 samplers. Switching heaps mid-frame can stall the GPU.
5. **Present through the flip model** (`DXGI_SWAP_EFFECT_FLIP_DISCARD`). It rejects `_SRGB` buffer formats, so create `R8G8B8A8_UNORM` buffers and an `_SRGB` render target view on top.
6. **Limit latency** with `DXGI_SWAP_CHAIN_FLAG_FRAME_LATENCY_WAITABLE_OBJECT`, waiting on the handle before sampling input.
7. **Write barriers with the enhanced API** in new code. Use `D3D12_BARRIER_LAYOUT_UNDEFINED` plus the discard flag when activating aliased render targets.
8. **Create pipeline states at load** and store them with `ID3D12PipelineLibrary`. Treat a creation during a frame as a logged defect.

## Pitfalls

- `ResizeBuffers` fails while anything references a back buffer: release render target views' resources and per-frame wrappers, and wait for the queue first.
- Constant buffer views need 256-byte alignment and texture upload rows a 256-byte pitch. A skewed or sheared texture is a row pitch bug.
- `SV_InstanceID` always starts at zero and ignores `StartInstanceLocation`. Pass the base offset yourself.
- Resetting a command allocator while its lists execute corrupts work without an immediate error. Tie each allocator to a fence value.
- Upload heaps are write-combined. Reading back from a mapped pointer, even through `+=`, is drastically slow.
- Omitting `NonUniformResourceIndex` works on hardware that happens to scalarise and shows wrong textures elsewhere.

## Verify

- Run the debug layer with GPU-based validation over a full level. Zero errors, including at shutdown with `ReportLiveObjects`.
- Take a PIX GPU capture. Check each pass's output, and look for empty gaps on the timeline caused by broad barriers.
- Display a 50% linear grey beside a black and white checkerboard. From a distance they match only if the sRGB view is applied exactly once.
- Delete the pipeline cache, play for five minutes and confirm that no frame logs a pipeline creation.

## References

- [Root signature limits](https://learn.microsoft.com/en-us/windows/win32/direct3d12/root-signature-limits)
- [HLSL dynamic resources (SM 6.6)](https://microsoft.github.io/DirectX-Specs/d3d/HLSL_SM_6_6_DynamicResources.html)
- [Enhanced barriers specification](https://microsoft.github.io/DirectX-Specs/d3d/D3D12EnhancedBarriers.html)
- [DirectX 12 Agility SDK](https://devblogs.microsoft.com/directx/directx12agility/)
