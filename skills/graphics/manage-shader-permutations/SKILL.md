---
name: manage-shader-permutations
description: Control shader variant explosion and first-use compilation hitches by choosing between static variants, specialization constants and runtime branches, and precaching pipelines. Use when shader builds take hours, a build ships hundreds of thousands of variants, players report stutter the first time an effect appears, or materials turn pink in a player build.
license: MIT
metadata:
  subcategory: shading
  technologies: hlsl, glsl, direct3d 12, vulkan, unity, unreal
  stage: optimize
  level: senior
  environment: any
  tools: dxc, pix, engine shader reports
  outputs: variant budget, keyword audit, pipeline precache list
  related: write-debuggable-shaders, eliminate-game-frame-hitches, build-direct3d-12-renderer, structure-vulkan-renderer
  version: '1.0'
  provenance: original
---

# Manage shader permutations

End state: a known, budgeted number of variants, each justified by a measured gain, and every pipeline needed in play created before its first draw.

## Discover

- Print the variant count per shader and per keyword. Variants multiply, so one unnecessary two-way keyword doubles the total. Ten of them are 1,024.
- Separate the two costs. Offline compilation (HLSL to DXIL or SPIR-V) slows builds. Driver compilation at pipeline creation causes hitches. Fewer variants help both; faster build machines help only the first.
- Log every pipeline created during a play session with a timestamp and frame time.

## Decisions

| Mechanism | Choose when |
|---|---|
| Static variant | The switch changes interpolators, `discard`, depth output, or the resources bound, or removes a large register-hungry block |
| Specialization constant (Vulkan, Metal function constant) | The switch is known at pipeline creation. It still makes one pipeline per value, but only one shipped binary |
| Uniform branch | The value is constant per draw and the skipped block is small. Modern GPUs skip uniform branches cheaply |
| Separate pass | The feature affects few pixels, such as wetness or snow |

A runtime branch is not free even when it is never taken: register allocation covers the worst path, and higher register use lowers the number of threads in flight. Measure with the vendor's shader analyser rather than counting instructions.

## Workflow

1. **Delete impossible combinations** in the build script, with explicit exclusion rules such as "no shadows on unlit".
2. **Convert quality-level keywords** that change a loop count or constant into uniforms.
3. **Strip by evidence.** Record variants actually requested across an automated playthrough of all levels and quality settings, and compile the union plus declared extras.
4. **Hash compile inputs**, including all include files, defines, compiler version and flags, and share the cache between CI and developers.
5. **Record full pipeline state**, not just shader names. Vertex layout, render target formats and blend state are part of the driver's key, so the right shader with the wrong formats still hitches.
6. **Precompile at load** on worker threads from that list, with a progress screen after a driver update.
7. **Split pipelines** with `VK_EXT_graphics_pipeline_library`: fast-link at first use, then replace with an optimised build in the background.

## Pitfalls

- In Unity, `shader_feature` variants unused by any material in the build are stripped. Enabling the keyword from script then falls back to another variant or pink. Use `multi_compile` for runtime toggles.
- Driver caches hide hitches on developer machines. Tests are valid only after clearing the driver cache.
- A fallback that silently uses the nearest variant hides missing entries. Draw in bright magenta in development builds.
- Pipeline caches are invalidated by driver updates, so a first launch after an update is always the slow case.

## Verify

- Fail CI when the variant count of any shader rises beyond its budget.
- Clear the driver cache, run the automated playthrough and assert that zero pipelines are created after loading.
- Compare images of all material test scenes before and after merging variants, since a removed keyword can silently disable a feature.
- Compare GPU time of the affected passes. Reject a merge that costs more than the agreed amount.

## References

- [VK_EXT_graphics_pipeline_library sample](https://docs.vulkan.org/samples/latest/samples/extensions/graphics_pipeline_library/README.html)
- [Unity shader keywords](https://docs.unity3d.com/Manual/shader-keywords.html)
- [Unreal PSO precaching](https://dev.epicgames.com/documentation/en-us/unreal-engine/pso-precaching-for-unreal-engine)
