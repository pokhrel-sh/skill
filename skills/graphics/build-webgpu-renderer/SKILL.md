---
name: build-webgpu-renderer
description: Build a WebGPU renderer or compute app that handles limits, async pipeline creation, device loss, buffer uploads and browser differences. Use when a page shows "exceeds the max storage buffer binding size limit", when WGSL rejects textureSample for non-uniform control flow, or when animated uniforms all take the last written value. For WebGL 2 see optimize-webgl-applications.
license: MIT
metadata:
  subcategory: apis
  technologies: webgpu, wgsl, javascript, typescript
  stage: implement
  level: mid
  environment: browser
  tools: chrome devtools, webgpu inspector
  outputs: device setup, render loop, resource upload path, fallback behaviour
  related: optimize-webgl-applications, write-compute-shader-algorithms, build-3d-web-games-with-threejs, render-massive-instanced-scenes
  version: '1.0'
  provenance: original
---

# Build a WebGPU renderer

End state: the app requests only the limits it needs, reports errors with the object that caused them, recovers from device loss, and falls back when WebGPU is missing.

## Workflow

1. **Request limits explicitly.** `requestDevice()` with no arguments returns the specification defaults even when the adapter supports more:

   | Limit | Default |
   |---|---|
   | `maxStorageBufferBindingSize` | 128 MiB |
   | `maxBufferSize` | 256 MiB |
   | `maxBindGroups` | 4 |
   | `maxStorageBuffersPerShaderStage` | 8 |
   | `maxColorAttachmentBytesPerSample` | 32 |

   Ask for `min(needed, adapter.limits[x])` and choose a lower-quality path if that is insufficient. Requesting more than the adapter has rejects the promise.
2. **Design bind groups by update frequency**: 0 per frame, 1 per pass, 2 per material, 3 per object. Object data goes in one storage buffer indexed by `instance_index`, or in a uniform buffer with dynamic offsets aligned to `minUniformBufferOffsetAlignment` (256).
3. **Never rewrite one uniform buffer between draws of a frame.** `queue.writeBuffer` runs in queue order, before the later `submit`, so all draws in the command buffer see the final value.
4. **Compile with `createRenderPipelineAsync`** during loading. The synchronous version defers the stall to the first submit that uses the pipeline.
5. **Configure the canvas** with `getPreferredCanvasFormat()`, which is never an sRGB format. Add the `-srgb` variant to `viewFormats` and render through that view, or encode in the shader.
6. **Fetch `getCurrentTexture()` once per frame** and do not store it. It expires after the frame's task.
7. **Handle `device.lost`** by rebuilding everything from CPU-side descriptions. Treat `reason === "destroyed"` as intentional.
8. **Record static draws into render bundles** when JavaScript encoding time dominates.

## Pitfalls

- WGSL `vec3f` has 16-byte alignment in uniform and storage structs, but size 12, so a following `f32` packs into the gap. JavaScript writers that pad to 16 misplace every later field.
- `textureSample` inside a branch on per-pixel data is a compile error. Compute gradients outside and call `textureSampleGrad`, or use `textureSampleLevel`.
- `copyBufferToTexture` needs `bytesPerRow` as a multiple of 256. `queue.writeTexture` does not.
- A nonzero `firstInstance` in an indirect buffer needs the `indirect-first-instance` feature.
- Validation errors are asynchronous and invalid objects propagate quietly. Wrap creation in `pushErrorScope("validation")` and set `label` on every object, otherwise the console names nothing.
- Chrome rounds timestamp queries to 100 microseconds unless its WebGPU developer features flag is on.

## Verify

- Call `device.destroy()` from the console during play. The loss handler must fire with reason `destroyed`; expose a test hook that treats it as an unexpected loss so the rebuild path is exercised too.
- Run on a phone and on an integrated GPU, using the default limits, and compare screenshots with desktop.
- Capture a frame with a WebGPU inspector extension, or launch Chrome's GPU process under RenderDoc or PIX, and check each attachment.
- `popErrorScope()` resolves to null for every resource and pipeline created at startup.

## References

- [WebGPU specification: limits](https://www.w3.org/TR/webgpu/#limits)
- [WGSL uniformity analysis](https://www.w3.org/TR/WGSL/#uniformity)
- [Chrome WebGPU developer features](https://developer.chrome.com/docs/web-platform/webgpu/developer-features)
