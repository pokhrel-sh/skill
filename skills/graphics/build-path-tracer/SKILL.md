---
name: build-path-tracer
description: Build an unbiased path tracer with importance sampling, next event estimation, MIS and Russian roulette, and prove it converges to the right answer. Use when an offline renderer is noisy, shows fireflies or dark edges, loses energy, or when a ground-truth reference is needed for a real-time renderer. For GPU acceleration structure APIs see implement-hardware-ray-tracing.
license: MIT
metadata:
  subcategory: ray-tracing
  technologies: c++, rust, python, cuda, hlsl
  stage: implement
  level: senior
  environment: any
  tools: image diff tool, pbrt or mitsuba
  outputs: path tracing integrator, furnace and convergence tests, reference images
  related: build-bounding-volume-hierarchies, implement-hardware-ray-tracing, implement-physically-based-shading, test-renderers-with-image-diffs
  version: '1.0'
  provenance: original
---

# Build a path tracer

End state: the integrator converges to the same image as an established renderer, noise falls at the expected rate, and any biased shortcut is an explicit option that is off for references.

## Workflow

1. **Start with the slowest correct version**: cosine-weighted directions, emission only on hit, fixed depth. Keep it as the oracle for every later optimisation.
2. **Carry throughput explicitly**: `beta *= f * abs(cosTheta) / pdf`. With cosine sampling of a Lambertian surface this collapses to the albedo, which is a useful unit test.
3. **Add next event estimation.** When sampling a light by area, convert the density: `pdfOmega = pdfArea * dist^2 / abs(cosLight)`. Omitting the conversion gives plausible pictures with wrong falloff near lamps.
4. **Combine with multiple importance sampling.** Weight light and BSDF samples by the power heuristic. After adding light sampling, emission found by a BSDF ray must be weighted too, or lights count twice. Delta BSDFs skip light sampling and take full weight.
5. **Sample visible normals** for GGX rather than the full distribution. This removes most high-weight samples at grazing angles.
6. **Terminate by Russian roulette** from about bounce 3, with survival probability `min(max3(beta), 0.95)`, dividing `beta` by it. Capping the depth instead loses energy, visible first in glass and white interiors.
7. **Offset ray origins** along the geometric normal in proportion to coordinate magnitude. A fixed epsilon leaks light in small scenes and gives acne in large ones.
8. **Seed per pixel, sample and dimension** with a hash or Owen-scrambled Sobol sequence. Seeding by `pixel + frame` repeats the pattern along diagonals.

## Pitfalls

- A single NaN sample poisons its pixel forever. Count and discard invalid samples, and fail tests when the count is above zero.
- Clamping sample radiance hides fireflies by removing energy. Leave it off for references, and fix the sampling of the path that causes them, often a caustic.
- Shading normals can send a reflected ray below the surface. Setting it to zero darkens edges, so test against the geometric normal and handle it deliberately.
- Comparing images after tone mapping hides errors in highlights. Compare linear EXR.
- Accumulating many thousands of samples in 32-bit sums stalls precision. Use a running mean or doubles.

## Verify

- **Furnace**: an enclosed scene with albedo 0.8 surfaces and emission 1 must converge to `1 / (1 - 0.8) = 5` everywhere.
- Swap estimators (BSDF only, light only, MIS). All must reach the same mean within noise; a different mean is a bug, not variance.
- Plot root mean square error against samples on log axes. The slope is -0.5 with random sampling: four times the samples halves the noise.
- Render the Cornell box in pbrt or Mitsuba with matching inputs and view a signed difference image. Structure in it, rather than uniform noise, points at the faulty term.

## References

- [Physically Based Rendering, 4th edition: light transport](https://pbr-book.org/4ed/Light_Transport_I_Surface_Reflection)
- [Sampling the GGX distribution of visible normals](https://jcgt.org/published/0007/04/01/)
- [Mitsuba 3 documentation](https://mitsuba.readthedocs.io/en/stable/)
