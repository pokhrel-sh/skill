---
name: debug-frames-with-renderdoc
description: Find why a frame renders wrong by capturing it in RenderDoc and working from the bad pixel back to the responsible draw, state or resource. Use when the screen is black, an object is missing, colours or depth are wrong, a texture shows garbage, or a capture will not open on another machine. For shader build flags see write-debuggable-shaders.
license: MIT
metadata:
  subcategory: diagnosis
  technologies: renderdoc, vulkan, direct3d 12, opengl
  stage: debug
  level: junior
  environment: windows, linux, android
  tools: renderdoc
  outputs: capture, identified faulty event, root cause
  related: write-debuggable-shaders, profile-gpu-frames, fix-shadow-artifacts, debug-gpu-crashes-and-device-lost
  version: '1.0'
  provenance: original
---

# Debug frames with RenderDoc

End state: a specific event and a specific wrong input are named, supported by a value seen in the capture, before any code is changed.

## Discover

- RenderDoc handles Vulkan, D3D11, D3D12 and OpenGL. It has no Metal support, so use Xcode's GPU capture on Apple platforms.
- Fix API validation errors first. A capture of invalid usage may replay differently from the live program.

## Workflow

1. **Capture**: launch from the UI and press F12, or from a shell:

   ```bash
   renderdoccmd capture --wait-for-exit --opt-ref-all-resources --capture-file ./frame ./my_renderer
   ```

   For a fault on one known frame, call `StartFrameCapture` and `EndFrameCapture` through the in-application API. It also covers headless and compute-only programs, which never present.
2. **Start from the pixel.** In the texture viewer select the final image, right-click the wrong pixel and open **pixel history**. It lists every write, and every fragment rejected with the reason.
3. **If something is missing**, find its draw by marker name, then follow the chain:

   | Check | Meaning |
   |---|---|
   | Draw is absent | CPU culling or submission |
   | Mesh viewer, input looks wrong | Vertex layout, stride or index buffer |
   | Output positions all have `w` of 0, NaN or lie outside the box | Matrix, or constants not bound |
   | "Highlight drawcall" overlay is empty | Clipped, culled by winding, or zero area |
   | "Depth test" overlay is red | Depth compare, clear value or reversed Z mismatch |
   | Passes everything but is invisible | Write mask, blend state, alpha of 0 |

4. **If the colour is wrong**, open the bound textures and constants for that draw. Compare with expected values, then debug the pixel shader for that fragment.
5. **If an input is wrong**, right-click the resource, list its uses, and jump to the event that last wrote it. Repeat until an event has good inputs and bad outputs.
6. **Test a hypothesis in place** by editing the shader in the capture before touching the code base.

## Pitfalls

- A texture that seems black may only have values above or below the displayed range. Use the range auto-fit, and check individual channels and mips.
- Viewing linear data with a gamma display setting, or the reverse, suggests errors that are not there.
- Replay serialises work, so races and missing barriers can disappear. A correct replay of a wrong live frame points to synchronisation.
- Captures are not portable between different GPUs. Share the machine's details, and expect replay elsewhere to fail or differ.
- Timings in the event browser are per event in isolation and unsuitable for optimisation.
- Unnamed resources and passes make all this slow. Add debug markers first.

## Verify

- State the finding as "event N reads X from resource Y, expected Z", and show that correcting only that input in the capture repairs the pixel.
- After the code fix, capture the same frame again and check the same event and pixel.
- Look at the whole frame and one more camera position for side effects.
- Save the image as a regression reference if the scene is part of an automated comparison.

## References

- [RenderDoc quick start](https://renderdoc.org/docs/getting_started/quick_start.html)
- [How do I inspect a pixel value](https://renderdoc.org/docs/how/how_inspect_pixel.html)
- [In-application API](https://renderdoc.org/docs/in_application_api.html)
