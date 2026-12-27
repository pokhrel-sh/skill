---
name: implement-grid-and-navmesh-pathfinding
description: Implement and tune game pathfinding on grids and navmeshes, including A* heuristics, path smoothing, agent sizes, dynamic obstacles and frame budgets. Use when units take odd zigzag routes, cut through wall corners, hug walls, stop short with a partial path, stall the frame when many request paths, or get an empty path on the first frame. Not for local avoidance and flocking; see implement-steering-and-crowds.
license: MIT
metadata:
  subcategory: ai
  technologies: any, recast, unity, godot
  stage: implement
  level: mid
  environment: any
  tools: navigation debug drawing
  outputs: navigation data, path service with budget, path validity tests
  related: implement-steering-and-crowds, build-behavior-trees, build-real-time-strategy-units, eliminate-game-frame-hitches, build-voxel-worlds
  version: '1.0'
  provenance: original
---

# Implement grid and navmesh pathfinding

End state: paths are as short as a reference search, wide agents never clip corners, unreachable targets give a deliberate response, and mass orders stay within a per-frame budget.

## Decisions

| World | Representation and search |
|---|---|
| Tiles, changing often | Grid with A* |
| Uniform-cost grid, large open areas | Jump point search; it does not support weighted terrain |
| 3D levels, varied agent sizes | Navmesh, one bake per agent size class |
| Many agents to one destination | Flow field: one Dijkstra from the goal, constant lookup per agent |
| Very large maps | Hierarchical: search between regions, refine locally on arrival |

## Workflow

1. **Match the heuristic to the movement.** Manhattan for 4 directions, octile for 8, Euclidean for any angle. Manhattan on an 8-connected grid overestimates and returns longer paths; Euclidean is valid there but explores more.

   ```python
   def octile(dx, dy, straight=10, diagonal=14):
       dx, dy = abs(dx), abs(dy)
       return straight * (dx + dy) + (diagonal - 2 * straight) * min(dx, dy)
   ```

   Integer costs also make results identical across machines. Scale the heuristic by the *lowest* terrain cost, or roads cheaper than 1.0 break optimality.
2. **Block diagonal moves past a corner** unless both adjacent cells are free.
3. **Break ties towards larger g** among equal f. On open maps this avoids expanding whole diamonds of equal cost.
4. **Smooth afterwards.** On grids use line-of-sight shortcuts; on navmeshes use the funnel algorithm over the polygon corridor. Never follow polygon centres.
5. **Bake navmesh from the agent's size.** For Recast, start with cell size `cs` at radius/2 or radius/3 and `ch` at half of `cs`, and round the radius *up* when converting to voxels.
6. **Snap both endpoints** to the nearest walkable location with a limited search distance, and report failure rather than snapping through a floor.
7. **Queue requests** with a time budget per frame. Let units start in the straight-line direction at once and correct when the path arrives.
8. **Follow by corridor position**, replanning when the target has moved a fraction of the remaining distance, not on a fixed fast timer.

## Pitfalls

- **Unreachable goals cost the most**: A* explores everything first. Precompute connected regions and reject in constant time, then path to the closest reachable point.
- **Partial counts as success.** Unity's `NavMesh.CalculatePath` returns true for a partial path; check `path.status`. It is also synchronous, so long paths hitch.
- **"Arrived" on the first frame.** In Unity, `remainingDistance` is not meaningful while `pathPending` is true; test both.
- **Empty path in Godot's `_ready`.** The navigation server synchronises after the first physics frame, so wait for one before querying.
- **Moving obstacles that carve** rebuild tiles each time they move. Carve only when stationary, and use avoidance for movers.
- **Stale open-list entries.** With a binary heap lacking decrease-key, push duplicates and skip those already closed.
- **Doors baked as walls or as open floor.** Use off-mesh links or areas with a changeable cost.
- **Search scratch arrays cleared per query** cost more than the search. Stamp nodes with a query number.

## Verify

- On 1,000 random maps, path cost equals plain Dijkstra's, and reachability agrees.
- Every segment of the smoothed path passes a swept test with the agent's radius.
- Order 200 units across the map at once, and record worst frame time and the delay until the last path arrives.
- Seal a room while units travel to it, and check that they respond on purpose.
- Draw the navmesh in the real level and inspect stairs, thin ledges, doorways and slopes for gaps or islands.

## References

- [Red Blob Games: Introduction to A*](https://www.redblobgames.com/pathfinding/a-star/introduction.html)
- [Amit's notes on heuristics](https://theory.stanford.edu/~amitp/GameProgramming/Heuristics.html)
- [Recast rcConfig parameters](https://recastnav.com/structrcConfig.html)
- [Unity NavMesh.CalculatePath](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/AI.NavMesh.CalculatePath.html)
