---
name: build-gpu-accelerated-desktop-ui
description: Render a custom desktop UI on the GPU with correct presentation, text quality, resizing and near-zero idle power. Use when a Direct3D, Metal, Vulkan or wgpu interface tears, lags behind the cursor, flickers or stretches during window resize, shows blurry text, drains battery while idle, or dies after sleep or a driver update.
license: MIT
metadata:
  subcategory: quality
  technologies: direct3d, metal, wgpu, vulkan, wayland
  stage: implement
  level: senior
  environment: windows, macos, linux
  tools: presentmon, instruments, renderdoc
  outputs: presentation layer, damage-driven frame loop, glyph pipeline, device-loss recovery
  related: implement-desktop-accessibility-apis, debug-gpu-crashes-and-device-lost, profile-gpu-frames, render-text-with-sdf-fonts, choose-desktop-application-framework
  version: '1.0'
  provenance: original
---

# Build a GPU-accelerated desktop UI

End state: frames are produced only when something changes, input reaches the screen within about two refresh intervals, and text matches the sharpness users expect from native apps.

## Workflow

1. **Invert the frame loop.** Games render continuously; interfaces must not. Block in the event loop, mark damage, and render once per vblank while damage or an animation exists. This decision is painful to retrofit.
2. **Choose presentation for latency.**
   - Windows: DXGI flip model (`DXGI_SWAP_EFFECT_FLIP_DISCARD` or `FLIP_SEQUENTIAL`) with a frame-latency waitable object. Wait on it *before* reading input, not after rendering.
   - macOS: `CAMetalLayer`. Call `nextDrawable()` as late as possible; it blocks when all drawables are in use.
   - Wayland: draw in response to `wl_surface.frame` callbacks. Compositors stop sending them for hidden windows, so nothing else may depend on them.
3. **Fix live resize on purpose.** On macOS set `presentsWithTransaction` during resize, commit, wait until scheduled, then present, so that content and window frame change together. On Windows, render synchronously inside `WM_SIZE`, because the modal resize loop starves your normal loop. Set the window background to your clear colour to hide any gap.
4. **Handle scale factors as fractions.** Lay out in logical units, snap edges to physical pixels, and rasterise glyphs at the final physical size. Under Wayland use `wp_fractional_scale_v1`, which reports the scale in 120ths; an integer buffer scale gets resampled and looks soft.
5. **Build the text path.** Shape with the platform or HarfBuzz, rasterise with the platform's rasteriser into an atlas keyed by font, size, glyph and subpixel offset, and blend with the correct gamma. Distance-field fonts suit zoomable canvases; at 12 to 16 px UI sizes hinted bitmaps are sharper.
6. **Batch by draw state.** Rounded rectangles, borders and shadows can share one instanced shader using signed distance, which keeps a full window to a few dozen draw calls.
7. **Plan for device loss.** Keep CPU copies of what you uploaded, or be able to regenerate it. Drivers update, laptops switch GPUs and remote sessions swap the adapter while the app runs.

## Pitfalls

- **ClearType on transparent layers.** Subpixel antialiasing needs a known opaque background. Text over translucent material has to fall back to greyscale, so decide per layer.
- **Occluded windows still rendering.** Check for `DXGI_STATUS_OCCLUDED` from `Present` and the window's occlusion state on macOS. Otherwise a minimised window may spin without vsync at full speed.
- **Blinking caret forcing full redraws.** Limit repaint to the damaged rectangle, or place the caret in its own small layer.
- **Shader compilation on first use** stalls the first menu opening. Create pipelines during startup, or use a cached pipeline library.
- **Assuming 60 Hz.** Animate by elapsed time, and expect the refresh rate to change when the window moves to another display.
- **Forgetting everything the native toolkit gave you**: IME preedit placement, accessibility tree, drag and drop, and context menus need explicit work and should be in the estimate.

## Verify

- With the app idle and visible, frame count stays constant for a minute and GPU use reads 0%.
- Capture with PresentMon on Windows: presentation mode is an independent-flip or composed-flip mode rather than a copy mode.
- Record the screen at 120 or 240 fps while resizing and dragging. There is no stretching and no gap at the trailing edge.
- Compare text beside a native app in a 400% screenshot at 100%, 125% and 200% scaling.
- Force a device removal with `dxcap -forcetdr` on Windows, or connect over Remote Desktop mid-session. The window recovers with its state.

## References

- [DXGI flip model](https://learn.microsoft.com/en-us/windows/win32/direct3ddxgi/for-best-performance--use-dxgi-flip-model)
- [Reduce latency with DXGI swap chains](https://learn.microsoft.com/en-us/windows/uwp/gaming/reduce-latency-with-dxgi-1-3-swap-chains)
- [CAMetalLayer presentsWithTransaction](https://developer.apple.com/documentation/quartzcore/cametallayer/presentswithtransaction)
- [Wayland fractional-scale protocol](https://wayland.app/protocols/fractional-scale-v1)
