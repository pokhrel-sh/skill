---
name: optimize-webgl-applications
description: Speed up and stabilise WebGL 2 applications by removing synchronous stalls, cutting state changes and handling context loss. Use when a canvas scene janks on load, DevTools shows long getError, readPixels or linkProgram calls, a page logs "Too many active WebGL contexts", or phones render blank after backgrounding the tab.
license: MIT
metadata:
  subcategory: apis
  technologies: webgl, glsl, javascript, three.js
  stage: optimize
  level: mid
  environment: browser
  tools: spector.js, chrome devtools
  outputs: performance baseline, stall fixes, context loss handling
  related: build-webgpu-renderer, reduce-draw-calls-and-overdraw, record-performance-traces-in-devtools, compress-gltf-textures-with-ktx2, build-3d-web-games-with-threejs
  version: '1.0'
  provenance: original
---

# Optimize WebGL applications

End state: no blocking GL call in the frame loop, shader compilation hidden behind loading, resolution matched to the device, and a page that restores itself after losing its context.

## Discover

- Record a DevTools performance trace of load plus ten seconds of use. Split time into JavaScript, GPU process and idle. If JavaScript is short while frames are long, the GPU is the limit.
- Halve the canvas's backing size. A large improvement means fragment cost; no change means draw calls, uploads or JavaScript.
- Capture one frame with Spector.js and count draws, program switches and redundant state calls.

## Workflow

1. **Remove round trips from the loop.** `getError`, `getParameter`, `getUniformLocation`, `checkFramebufferStatus` and CPU `readPixels` each synchronise with the GPU process. Cache locations at link time and compile error checks out of production builds.
2. **Compile in parallel.** Issue every `compileShader` and `linkProgram` first and query status afterwards. With `KHR_parallel_shader_compile`, poll `COMPLETION_STATUS_KHR` per frame and draw a placeholder until ready. Calling `getShaderParameter` after each compile serialises the whole batch.
3. **Make readback asynchronous**: `readPixels` into a `PIXEL_PACK_BUFFER`, then `fenceSync`, poll `clientWaitSync` with a zero timeout on later frames, then `getBufferSubData`.
4. **Use one immutable VAO per mesh and format.** Changing attributes on a shared VAO makes the browser recompute its bounds checks for every draw.
5. **Batch** with instancing, `WEBGL_multi_draw` where present, and uniform buffers for per-frame data.
6. **Cap resolution.** Size from `devicePixelContentBoxSize`, then clamp the pixel ratio, starting at 2. A ratio of 3 shades 2.25 times the pixels of 2.
7. **Discard what is not read.** Call `invalidateFramebuffer` on depth and MSAA attachments after resolving, which saves memory traffic on phones.
8. **Upload compressed textures** through KTX2 so GPU memory shrinks too. A JPEG is fully decompressed: 2048x2048 RGBA with mips takes about 21 MiB.

## Pitfalls

- `UNPACK_FLIP_Y_WEBGL` and premultiply settings are ignored for `ImageBitmap` sources. Pass `imageOrientation` and `premultiplyAlpha` to `createImageBitmap` instead.
- `antialias: true` affects only the default framebuffer. Scenes drawn through post-processing need `renderbufferStorageMultisample` and `blitFramebuffer`.
- Browsers limit live contexts, commonly to about 16, and drop the oldest. Component frameworks that remount a canvas leak them. Call `WEBGL_lose_context.loseContext()` on unmount.
- Declaring `highp` in GLSL and testing only on desktop hides `mediump` failures, because desktops run both at 32 bits.
- Without `preventDefault()` in the `webglcontextlost` handler, `webglcontextrestored` never fires.

## Verify

- Repeat the baseline trace on the same mid-range phone. Compare the 95th percentile frame time, not the average.
- Trigger `loseContext()` and `restoreContext()` from the console. The scene returns looking the same in a side-by-side screenshot.
- Inspect the Spector.js capture again. The draw count fell and the final image did not change.
- Mount and unmount the viewer 30 times with no context warning.

## References

- [MDN WebGL best practices](https://developer.mozilla.org/en-US/docs/Web/API/WebGL_API/WebGL_best_practices)
- [KHR_parallel_shader_compile](https://registry.khronos.org/webgl/extensions/KHR_parallel_shader_compile/)
- [WEBGL_lose_context](https://registry.khronos.org/webgl/extensions/WEBGL_lose_context/)
