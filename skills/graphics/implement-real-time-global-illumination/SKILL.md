---
name: implement-real-time-global-illumination
description: Select and implement dynamic indirect lighting, from baked probes and DDGI to surface caches and ReSTIR, with leak control and stable convergence. Use when a dynamic scene needs bounced light, when light leaks through walls, when rooms stay bright after a lamp turns off, or when indirect light boils.
license: MIT
metadata:
  subcategory: lighting
  technologies: hlsl, glsl, dxr, vulkan ray tracing, unreal
  stage: design
  level: staff
  environment: any
  tools: renderdoc, gpu profiler, offline path tracer
  outputs: technique decision, probe or cache system, reference comparisons
  related: implement-hardware-ray-tracing, implement-screen-space-ambient-occlusion, implement-image-based-lighting, build-path-tracer
  version: '1.0'
  provenance: original
---

# Implement real-time global illumination

End state: indirect light responds to scene changes within an agreed time, matches a path-traced reference in direction and overall level, and has a scalable fallback on the lowest target hardware.

## Discover

- List what truly changes at runtime: sun, local lights, geometry, materials. Static geometry with a moving sun needs far less than destruction does.
- Get the lowest GPU in scope and its share of the frame. This eliminates most options.
- Render three or four path-traced references of the hardest rooms now, before anyone has opinions about the result.

## Decisions

| Situation | Start with |
|---|---|
| Lighting is static | Lightmaps plus baked probes. Nothing dynamic is as good for the cost |
| Few lighting states | Several baked sets, blended |
| Dynamic lights, ray tracing available, diffuse only | DDGI: a probe grid with irradiance and visibility |
| Small detail and glossy bounce matter, high-end GPUs | Surface cache or ReSTIR GI with a denoiser |
| Unreal project | Lumen, and tune it before writing anything |

## Workflow

For the probe-volume route, which most mid-range targets end up with:

1. **Space probes by room scale**, around 1 to 2 m indoors, with coarser outer cascades that scroll with the camera.
2. **Trace 64 to 256 rays per updated probe** with a new random rotation each frame, and update only a subset of probes per frame.
3. **Store octahedral maps**: for example 6x6 irradiance and 14x14 distance texels, each with a 1-texel border so bilinear filtering works.
4. **Blend over time** with a history weight near 0.97. Lower it for a probe when its new value differs strongly, so a switched light does not linger.
5. **Weight the 8 neighbours by visibility**, using mean and squared distance in a Chebyshev test, and offset the lookup point along the normal and toward the viewer. This is what stops leaks through walls.
6. **Relocate or disable probes inside geometry**, detected by a high fraction of back-face hits.
7. **Feed the previous frame's irradiance into ray hits** for infinite bounces.

## Pitfalls

- Recursive bounces with albedo near 1 gain energy until the room glows. Clamp albedo at about 0.9 in the feedback path only.
- Walls thinner than half the probe spacing leak whatever the weighting. Thicken them or place volumes per room.
- Tiny bright emitters are hit by few rays, giving slow flicker. Represent them as analytic lights and exclude them from the rays.
- Adding ambient light or a sky fill "to help dark corners" on top of GI removes the contrast that makes it believable.
- Contact shadows are absent at probe resolution. Multiply by short-range ambient occlusion, but only within the scale probes miss.

## Verify

- Compare with the references using the same exposure and display the difference. Judge the average level first, then direction, then leaks.
- Close a sealed box around the camera at noon. Inside must be black.
- Switch the only light off and measure the time until residual light is below 5%.
- Draw probes as shaded spheres, coloured by state, to find dead or buried ones.
- Record a slow camera move to video and inspect flat walls for low-frequency flicker.

## References

- [Dynamic diffuse global illumination with ray-traced irradiance fields](https://jcgt.org/published/0008/02/01/)
- [RTXGI DDGI volume reference](https://github.com/NVIDIAGameWorks/RTXGI-DDGI/blob/main/docs/DDGIVolume.md)
- [ReSTIR GI: path resampling for real-time path tracing](https://research.nvidia.com/publication/2021-06_restir-gi-path-resampling-real-time-path-tracing)
- [Lumen technical details](https://dev.epicgames.com/documentation/en-us/unreal-engine/lumen-technical-details-in-unreal-engine)
