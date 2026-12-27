---
name: debug-gpu-crashes-and-device-lost
description: Diagnose GPU hangs, page faults and device removal using breadcrumbs, fault reports and vendor crash dumps, then narrow them to a pass and resource. Use when seeing DXGI_ERROR_DEVICE_REMOVED, DXGI_ERROR_DEVICE_HUNG, VK_ERROR_DEVICE_LOST, a TDR, a black flash with driver recovery, or crashes reported only by players. For wrong images without a crash see debug-frames-with-renderdoc.
license: MIT
metadata:
  subcategory: diagnosis
  technologies: direct3d 12, vulkan, dred, aftermath
  stage: debug
  level: senior
  environment: windows, linux
  tools: dred, radeon gpu detective, nsight aftermath, validation layers
  outputs: crash report capture, faulting pass and resource, fix, telemetry
  related: synchronize-vulkan-barriers-and-queues, write-debuggable-shaders, debug-native-crashes-from-core-dumps, manage-gpu-memory-and-streaming, structure-vulkan-renderer
  version: '1.0'
  provenance: original
---

# Debug GPU crashes and lost devices

End state: the report names the GPU work in flight and any faulting address, the cause is reproduced or excluded by evidence, and shipped builds send the same report home.

## Workflow

1. **Ignore the CPU call stack.** The device was lost earlier; `Present` or the next submit merely notices. Call `GetDeviceRemovedReason()` at once and log it with the driver version.
2. **Separate the classes:**

   | Class | Signs | Usual causes |
   |---|---|---|
   | Timeout | `DEVICE_HUNG`, a freeze of about 2 seconds first | Endless shader loop, enormous dispatch, garbage indirect counts, a wait on a fence never signalled |
   | Page fault | An address in the report, instant | Resource freed while in use, bad descriptor or buffer address |
   | Driver or hardware | Many titles affected, overclocks | Reproduces on one driver or machine only |

3. **Turn on DRED before creating the D3D12 device**: get `ID3D12DeviceRemovedExtendedDataSettings1`, and force auto-breadcrumbs and page faults on. After removal, query `ID3D12DeviceRemovedExtendedData1`. Breadcrumbs cost 2 to 5% in typical games by Microsoft's measurement, so ship them to a sample of users or behind a switch.
4. **On Vulkan** use `VK_KHR_device_fault` or the older `VK_EXT_device_fault` for addresses and vendor binaries. Write your own markers with `vkCmdWriteBufferMarkerAMD` or NVIDIA diagnostic checkpoints for progress.
5. **Capture a vendor dump**: Radeon GPU Detective on AMD, Nsight Aftermath on NVIDIA. Both map faults to shader lines if the build's debug files were kept.
6. **Read progress correctly.** The last completed marker and the first unfinished one bound a set of candidates. GPUs overlap passes, so force full barriers between them to shrink it.
7. **Correlate the address** with a log of resource creation and destruction, including names and GPU ranges. A match with something freed a frame or two earlier settles it.
8. **Reproduce harder**: GPU-assisted validation, delayed frees disabled, small frame allocators, low clock speed.

## Pitfalls

- Raising the `TdrDelay` registry value hides timeouts on one machine and never fixes players. Use it only for debugging long shaders.
- Capturing with RenderDoc or PIX changes timing and lifetimes, often hiding the fault.
- Robust buffer access turns bad reads into zeros on some paths but not for raw buffer addresses or descriptor indexing.
- Out-of-memory can surface as device removal. Log the budget with each report.
- Continuing after loss is undefined. Rebuild the device from CPU-side data, or show a message and exit cleanly.

## Verify

- Add developer commands that trigger an endless loop and a use-after-free on the GPU. Confirm that each yields a report naming the right pass.
- After the fix, run the reproduction for ten times its former mean time to failure.
- Check visually that the suspect pass still draws, by comparing a frame with one from before the change.
- Track crashes per thousand sessions by GPU family and driver for the next release.

## References

- [Device removed extended data (DRED)](https://microsoft.github.io/DirectX-Specs/d3d/DeviceRemovedExtendedData.html)
- [VK_KHR_device_fault](https://docs.vulkan.org/refpages/latest/refpages/source/VK_KHR_device_fault.html)
- [Radeon GPU Detective](https://gpuopen.com/radeon-gpu-detective/)
- [TDR registry keys](https://learn.microsoft.com/en-us/windows-hardware/drivers/display/tdr-registry-keys)
