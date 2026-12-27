---
name: build-cad-geometry-kernels
description: Build CAD features on a B-rep kernel such as Open CASCADE, handling tolerances, failed booleans, persistent references and tessellation. Use when a boolean or fillet fails or returns an invalid solid, parametric models break after an upstream edit, imported STEP parts have gaps, or volumes come out negative. Not for polygon and mesh algorithms; see build-computational-geometry-algorithms.
license: MIT
metadata:
  subcategory: engines-and-science
  technologies: open cascade, c++, python, step
  stage: implement
  level: staff
  environment: desktop or server
  tools: open cascade
  outputs: modelling operations, healing step, naming scheme, geometry regression corpus
  related: build-computational-geometry-algorithms, prepare-meshes-for-3d-printing, clean-broken-meshes, simplify-meshes-with-quality-control, ensure-numerical-stability
  version: '1.0'
  provenance: original
---

# Build on CAD geometry kernels

End state: each modelling operation returns a checked valid solid or a specific error, and downstream features still find their faces after an upstream edit.

## Discover

Do not write a kernel. Surface intersection alone has absorbed decades of work. Select by need: Open CASCADE (open source, LGPL with exception), Parasolid or ACIS (commercial, more robust blends), Manifold or a similar library if triangle solids suffice. Meshes suffice for printing and visualisation; B-rep is required for STEP exchange, exact fillets and drawings.

## Workflow

1. **Separate topology from geometry in your thinking.** Faces, edges and vertices refer to surfaces, curves and points, and each carries its own tolerance. An edge is "on" a face only within that tolerance.
2. **Fix the units and the size range.** Open CASCADE's base precision is 1e-7 and suits millimetres for parts from about a millimetre to some metres. Modelling in metres places small features near the tolerance.
3. **Wrap every operation:** build, check the operation's error status, run `BRepCheck_Analyzer`, confirm the expected number of solids and a plausible volume, then commit.
4. **Order features for robustness**: large booleans first, small holes next, fillets and chamfers last, largest radius first. Unite tools into one compound and cut once instead of 200 times; it is faster and accumulates less tolerance.
5. **Heal imports before use**: `ShapeFix_Shape`, sewing with an explicit tolerance, then check for free edges.
6. **Persist references by history.** Query the operation for `Modified`, `Generated` and `IsDeleted` shapes and carry names through. Add geometric signatures (surface type, adjacency, position) as a fallback for ambiguous cases.
7. **Tessellate for display with both linear and angular deflection**, relative to part size, and cache per face.

## When a boolean fails

- Coplanar or tangent faces and edges that nearly coincide are the usual reason. Extend the tool through the body by a clear margin so that no faces are shared.
- Set a fuzzy value (`SetFuzzyValue`) slightly larger than the actual gap, for example 1e-5 to 1e-4 mm. Large values merge real features.
- Reduce to the two faces concerned with a section operation. If that fails, the input is at fault.
- Unify coplanar faces after a union (`ShapeUpgrade_UnifySameDomain`); leftover seams break later fillets.

## Pitfalls

- **Tolerances only grow.** Each operation may enlarge them, and after dozens an edge tolerance can exceed a small feature. Log the maximum after each step.
- "Edge 14" is not an identity. Indices change with any upstream edit, which is why fillets jump. This is the topological naming problem.
- A valid shape may still be wrong: a shell oriented inside out gives negative volume, and a compound may contain two solids where you expect one.
- Fillets fail where the radius exceeds the local curvature or neighbouring edge length. Report the maximum feasible radius to the user.
- STEP carries units and an assembly structure. Reading only the shape loses both, and a factor of 25.4 is the typical sign.
- Kernel calls can crash or run for minutes. On servers use a worker process with a time limit.

## Verify

- Keep a corpus of real failing parts, with volume, area, face count and maximum tolerance as expected values with margins.
- Sweep each parameter over its permitted range, including values at which faces coincide.
- Export to STEP, read it back and compare volume to within 1e-6 relative.
- Look at section views of the result; correct volume does not exclude an internal void.

## References

- [Open CASCADE modelling algorithms](https://occt3d.com/dev/doc/overview/html/occt_user_guides__modeling_algos.html)
- [Open CASCADE source and issues](https://github.com/Open-Cascade-SAS/OCCT)
- [Manifold library](https://github.com/elalish/manifold)
