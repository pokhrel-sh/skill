---
name: build-computational-geometry-algorithms
description: Implement or select polygon, triangulation, hull and proximity algorithms that survive degenerate input through robust predicates and snapping. Use when a triangulation crashes on collinear points, polygon union leaves slivers, a point on a line is reported off it, or results change with point order. Not for solid modelling; see build-cad-geometry-kernels.
license: MIT
metadata:
  subcategory: engines-and-science
  technologies: cgal, geos, clipper2, c++, python
  stage: implement
  level: senior
  environment: any
  tools: geos or cgal, property-based testing
  outputs: algorithm choice, robust predicates, degenerate-case tests
  related: build-cad-geometry-kernels, repair-invalid-geometries, index-locations-with-h3-or-s2, ensure-numerical-stability, write-property-based-tests
  version: '1.0'
  provenance: original
---

# Build computational geometry algorithms

End state: the algorithm terminates with topologically valid output on every input, including duplicates, collinear runs and shared edges, and the rounding policy is a written decision.

## Workflow

1. **Reuse first.** GEOS (or Shapely) for planar polygons, Clipper2 for offsets and booleans on integer coordinates, CGAL for exact constructions and 3D, Boost.Polygon or Triangle for Voronoi and Delaunay. Check licences: much of CGAL is GPL or commercial.
2. **Find the predicates** on which your algorithm branches: orientation, in-circle, side of plane. Nothing else should decide topology.
3. **Make the predicates exact.** The naive orientation determinant in doubles gives the wrong sign for a sizeable share of nearly collinear triples, and an inconsistent sign breaks loops that assume a consistent ordering.

   ```python
   from fractions import Fraction

   def orient(a, b, c):
       l = (b[0] - a[0]) * (c[1] - a[1])
       r = (b[1] - a[1]) * (c[0] - a[0])
       det = l - r
       if abs(det) > 3.4e-16 * (abs(l) + abs(r)):
           return (det > 0) - (det < 0)
       ax, ay, bx, by, cx, cy = map(Fraction, (*a, *b, *c))
       exact = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
       return (exact > 0) - (exact < 0)
   ```

   The floating-point filter settles almost all calls, so exact arithmetic costs little on average. In C or C++ use Shewchuk's adaptive predicates.
4. **Decide how new points are rounded.** Intersections of double segments are not representable as doubles. Either keep exact numbers, or snap everything to a grid and rebuild topology on it. In Shapely 2, pass `grid_size` to `union`, `intersection` and similar.
5. **List the degeneracies and define the result for each**: duplicate points, collinear overlap, a vertex on an edge, zero area, touching holes, self-intersection.
6. **Index before pairwise tests**: a sweep line, STR-tree or uniform grid. A grid is simplest and fastest for evenly distributed objects of similar size.

## Integer coordinates

Scaling to integers makes predicates exact if the products fit. For an orientation test in signed 64-bit integers, keep coordinates below 2^30 in magnitude. In-circle needs about four times the coordinate bits, so use 128-bit or multi-word arithmetic there.

## Pitfalls

- **Epsilon comparisons are not transitive**: a equals b and b equals c, yet a differs from c. Sorting with such a comparator is undefined behaviour in C++.
- `line.contains(line.interpolate(d))` is usually false, since the interpolated point has been rounded off the line. Test distance against a tolerance.
- Large offsets such as projected coordinates near 5,000,000 consume the bits you need. Subtract a local origin first.
- A point-in-polygon ray through a vertex counts twice unless the edge rule is half-open: `(y1 > y) != (y2 > y)`.
- Longitude and latitude are not planar. Near the antimeridian and the poles, planar results are simply wrong.
- Symbolic perturbation avoids special cases but yields zero-area output elements. Filter them.

## Verify

- Fuzz with points from a tiny integer grid such as 0 to 4. It produces more degeneracies in a minute than random reals in a year.
- Check invariants: area(A) + area(B) = area(A or B) + area(A and B); Euler's formula; empty circumcircles.
- Rotate the input order, translate and mirror it. Topology stays the same.
- Compare with an exact or brute-force oracle on small inputs, and plot failing cases.

## References

- [Shewchuk, robust geometric predicates](https://www.cs.cmu.edu/~quake/robust.html)
- [CGAL 2D and 3D kernel](https://doc.cgal.org/latest/Kernel_23/index.html)
- [Shapely set operations and grid_size](https://shapely.readthedocs.io/en/stable/reference/shapely.union.html)
