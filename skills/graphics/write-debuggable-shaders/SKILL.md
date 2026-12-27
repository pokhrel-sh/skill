---
name: write-debuggable-shaders
description: Write shaders that can be stepped through, printed from and inspected, with compiler debug flags, named resources, debug views and NaN detection. Use when RenderDoc's debug button is greyed out, only disassembly is shown, black squares spread through bloom, or a shader bug appears on one GPU only. For navigating a capture see debug-frames-with-renderdoc.
license: MIT
metadata:
  subcategory: shading
  technologies: hlsl, glsl, slang, spir-v, dxc
  stage: debug
  level: mid
  environment: any
  tools: dxc, glslang, renderdoc, vulkan validation layers
  outputs: debug build configuration, debug view system, shader printf setup
  related: debug-frames-with-renderdoc, manage-shader-permutations, debug-gpu-crashes-and-device-lost
  version: '1.0'
  provenance: original
---

# Write debuggable shaders

End state: any pixel can be opened at source level, any intermediate can be put on screen without editing a shader, and invalid numbers are caught in the pass that made them.

## Workflow

1. **Embed source-level debug information** in development builds:

   ```bash
   # HLSL to DXIL
   dxc -T ps_6_6 -E main -Zi -Qembed_debug -Od shade.hlsl -Fo shade.dxil
   # HLSL to SPIR-V
   dxc -spirv -T ps_6_6 -E main -fspv-debug=vulkan-with-source -Od shade.hlsl -Fo shade.spv
   # GLSL to SPIR-V
   glslang -V -gVS -Od shade.frag -o shade.spv
   ```

   Plain `-g` on SPIR-V gives names and lines but not the stepping that RenderDoc needs.
2. **Keep shipping symbols.** Compile release shaders with `-Zi -Zsb -Fd pdbs/` so the PDB name comes from the bytecode hash, strip the binary, and archive the folder per build. Crash tools need those files later.
3. **Name everything**: `SetName`, `vkSetDebugUtilsObjectNameEXT`, and marker scopes per pass. A capture full of "Texture 2041" costs time on every bug.
4. **Build a debug view switch** as a uniform integer handled in one function at the end of shading: base colour, world normal, roughness, light count, mip level, motion vectors, cascade index. Bypass tone mapping when it is active.
5. **Print from shaders**: `debugPrintfEXT` in GLSL, `printf` in HLSL and Slang for Vulkan. Run with `VK_LAYER_PRINTF_ONLY_PRESET=1` and `VK_LAYER_PRINTF_TO_STDOUT=1`, and guard by pixel, such as the cursor position, or you will receive millions of lines.
6. **Trap invalid values at pass boundaries.** Paint them in magenta in debug views, and count them in a small buffer read back by the CPU.
7. **Replace hidden assumptions with checks**: denominators, `normalize` of possibly zero vectors, `pow` with a negative base, `acos` and `sqrt` slightly out of range.

## Pitfalls

- `isnan()` can be optimised away under relaxed float rules. Test the bits, `(asuint(x) & 0x7fffffff) > 0x7f800000`, or compile that shader with `-Gis`.
- One NaN pixel becomes a growing black block, because every bloom downsample and temporal pass spreads it. Look at the first pass where it is a single pixel.
- `max(x, 0)` often launders a NaN into zero, but which operand survives is not portable. It hides the cause on one vendor.
- Bugs that vanish with `-Od` are usually uninitialised variables, missing `NonUniformResourceIndex`, or 16-bit overflow.
- Two passes that must yield equal depth need `precise` or `invariant` on position. Otherwise different optimisation gives z-fighting in depth-equal passes.

## Verify

- Open a capture, right-click a pixel, choose debug, and confirm that your source and local variable names appear.
- Inject `0.0 / 0.0` for one pixel behind a debug flag. The counter reports it and the overlay marks it at the originating pass.
- Cycle through all debug views on a known scene and compare each to a saved image.
- Confirm that release shader binaries contain no source by searching them for a known comment string.

## References

- [RenderDoc: how do I debug a shader](https://renderdoc.org/docs/how/how_debug_shader.html)
- [Debug printf in the validation layers](https://github.com/KhronosGroup/Vulkan-ValidationLayers/blob/main/docs/debug_printf.md)
- [RenderDoc: how do I use shader debug information](https://renderdoc.org/docs/how/how_shader_debug_info.html)
