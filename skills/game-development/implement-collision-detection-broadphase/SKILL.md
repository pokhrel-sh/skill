---
name: implement-collision-detection-broadphase
description: Choose and implement a collision broadphase (uniform grid, spatial hash, sweep and prune, dynamic AABB tree) that produces candidate pairs cheaply. Use when collision checks are O(n squared), frame time explodes past a few hundred objects, a grid slows down with mixed object sizes, pairs are reported twice, or fast objects are missed. Not for ray-tracing hierarchies; see build-bounding-volume-hierarchies.
license: MIT
metadata:
  subcategory: physics
  technologies: any, cpp
  stage: implement
  level: senior
  environment: any
  tools: profiler
  outputs: broadphase implementation, pair-count metrics, brute-force equivalence test
  related: stabilize-game-physics, build-bounding-volume-hierarchies, optimize-cpp-cache-locality, build-rigid-body-solver, implement-steering-and-crowds
  version: '1.0'
  provenance: original
---

# Implement a collision detection broadphase

End state: candidate pairs match a brute-force reference exactly (none missing), the ratio of candidates to real contacts is low, and cost grows close to linearly with object count.

## Decisions

| Situation | Structure |
|---|---|
| Up to roughly 100 to 200 movers | Brute force over a packed array of AABBs; often beats everything because it is contiguous and vectorises |
| Many objects of similar size, bounded world | Uniform grid, rebuilt every tick by counting sort |
| The same, in an unbounded or sparse world | Spatial hash |
| Mixed sizes, many static objects, raycasts needed | Dynamic AABB tree, with separate trees for static and moving |
| Slow, coherent motion | Sweep and prune with persistent sorted axes |

Benchmark your own distribution. Clustering, not count, decides which wins.

## Workflow

1. **Filter before geometry.** Apply layer masks when inserting or pairing: bullets that never hit bullets should not generate pairs.
2. **Measure the baseline**: objects, candidate pairs, actual contacts, milliseconds.
3. **For grids, set cell size to about the largest common object's diameter.** Each object then touches at most 4 cells in 2D and 8 in 3D. Put outliers, such as a boss or a floor, in a separate list.
4. **Rebuild rather than update.** Counting sort into two flat arrays (`cell_start`, `items`) avoids per-cell allocation and is usually cheaper than incremental removal.
5. **For trees, store fattened AABBs.** Pad by a small margin plus predicted motion, and reinsert only when the real box leaves the fat one. Insert by surface-area cost, and rotate to keep balance.
6. **Report each pair once.** With grids, accept a pair only in the cell containing the minimum corner of the two boxes' intersection. It needs no hash set.
7. **Sweep fast movers**: use the AABB of start and end positions, then let the narrow phase calculate the time of impact.

## Pitfalls

- **Negative coordinates.** Integer truncation maps -0.5 and 0.5 to the same cell, producing a double-width cell at the origin. Use `floor`.
- **Hash collisions are not proximity.** Two distant cells can share a bucket, so always compare the AABBs, or store the cell coordinates.
- **Sweep and prune on one axis** degenerates when objects line up on it, as units on flat ground do when sorting by height. Choose the axis with the highest variance.
- **Teleports and explosions** break the temporal coherence that incremental sorting depends on: insertion sort becomes quadratic for that frame.
- **Mutating the structure in collision callbacks.** Queue spawns and removals until pairs have been processed.
- **Pair order that depends on memory addresses** makes simulation non-deterministic. Sort pairs by stable IDs before solving.
- **Swept boxes on long diagonals** are huge. Split the path or use a segment query for bullets.
- **Including static against static.** Thousands of level pieces produce permanent pairs with no purpose.

## Verify

- For 10,000 random scenes, including negative coordinates, touching edges, zero-size and huge objects, the pair set equals brute force after AABB filtering.
- Plot time for 100, 1,000 and 10,000 objects, both uniform and all clustered in one spot; the clustered case is the honest one.
- Track candidates per contact in real gameplay. A high ratio points to wrong cell size, margin or masks.
- Draw cells or tree boxes over the running game and watch for boxes that lag behind their objects.
- Fire the fastest projectile at the thinnest wall from 1,000 angles, with no pass-through.

## References

- [Game Programming Patterns: Spatial Partition](https://www.gameprogrammingpatterns.com/spatial-partition.html)
- [NVIDIA: Thinking Parallel, collision detection](https://developer.nvidia.com/blog/thinking-parallel-part-i-collision-detection-gpu/)
- [Erin Catto: Continuous Collision (GDC 2013)](https://box2d.org/files/ErinCatto_ContinuousCollision_GDC2013.pdf)
