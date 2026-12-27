---
name: build-bounding-volume-hierarchies
description: Build and traverse bounding volume hierarchies for ray casting, picking or collision, using binned SAH, tight nodes, ordered traversal and refitting. Use when ray casts scale linearly with triangles, a BVH misses hits on flat or axis-aligned geometry, NaN appears in slab tests, or performance decays for animated meshes. For DXR or Vulkan structures see implement-hardware-ray-tracing.
license: MIT
metadata:
  subcategory: ray-tracing
  technologies: c++, rust, compute shaders
  stage: implement
  level: senior
  environment: any
  tools: cpu profiler
  outputs: bvh builder, traversal kernel, brute-force equivalence tests
  related: build-path-tracer, implement-hardware-ray-tracing, implement-collision-detection-broadphase, optimize-cpp-cache-locality, build-computational-geometry-algorithms
  version: '1.0'
  provenance: original
---

# Build bounding volume hierarchies

End state: queries return exactly what brute force returns, visiting a small, measured number of nodes, with a rebuild policy for moving geometry.

## Decisions

| Builder | Choose when |
|---|---|
| Binned SAH, top down | Default for static or load-time builds |
| SAH with spatial splits | Long thin triangles, such as architecture; memory grows from duplicated references |
| Morton-order (LBVH) plus treelet optimisation | GPU or per-frame builds |
| Refit only | Small deformation with unchanged topology |

Before writing one, check whether Embree or a small permissive library already fits. Owning a builder makes sense for custom primitives, unusual platforms or learning.

## Workflow

1. **Bin centroids, not bounds.** Use 8 to 32 bins over the **centroid** extent on all three axes. Binning over the primitive bounds wastes bins when large triangles are present.
2. **Evaluate the cost** as `traverse + (areaL * nL + areaR * nR) / areaParent * intersect`, and create a leaf when no split beats intersecting everything, typically at 4 triangles or fewer.
3. **Handle degenerate input.** When all centroids coincide, split by count. Without this, duplicated triangles recurse forever.
4. **Lay out nodes in 32 bytes**: two `float3` bounds, a child or first-primitive index and a count. Store siblings adjacent, so one cache line holds the pair.
5. **Traverse near child first** with an explicit stack, and discard popped nodes whose entry distance exceeds the current closest hit.
6. **Write the slab test for NaN.** A ray lying in a slab plane with zero direction computes `0 * inf`. Order the `min` and `max` operands so the NaN operand is dropped, and document it, because `std::min(a, b)` and SSE `minps` differ from IEEE `minNum`.
7. **Use two levels for instances.** Transform the ray into object space and **do not renormalise** its direction, so hit distances stay comparable between instances.
8. **For motion**, refit bottom-up and rebuild when total cost exceeds the freshly built cost by a chosen factor, starting around 1.5.

## Pitfalls

- Flat geometry gives zero-thickness boxes that can be missed through rounding. Widen the far distance by a few units in the last place, as pbrt does.
- Fixed stacks overflow on unbalanced trees. Bound the depth at build time and assert it.
- Any-hit shadow queries should exit immediately. Reusing the closest-hit routine wastes most of the work.
- Counting only build time or only trace time picks the wrong builder. Add them for the actual number of rays per rebuild.

## Verify

- Compare a million random rays, plus axis-parallel ones and rays starting inside boxes, with brute force. Hit ID and distance must match, except for ties on shared edges.
- Report nodes and triangles visited per ray, and SAH cost. These are independent of machine load, so check them in CI.
- Display the visit count as a heat map over a rendered image. Hot streaks follow long thin triangles.
- Test an empty mesh, one triangle, a thousand identical triangles and coordinates near 1e6.

## References

- [PBRT 4th edition: bounding volume hierarchies](https://pbr-book.org/4ed/Primitives_and_Intersection_Acceleration/Bounding_Volume_Hierarchies)
- [How to build a BVH, by Jacco Bikker](https://jacco.ompf2.com/2022/04/13/how-to-build-a-bvh-part-1-basics/)
- [Robust BVH ray traversal](https://jcgt.org/published/0002/02/02/)
