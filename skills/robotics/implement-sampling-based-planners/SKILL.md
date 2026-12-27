---
name: implement-sampling-based-planners
description: Implement and benchmark RRT, RRT-Connect, RRT* or PRM for robot configuration spaces, with correct metrics, edge checking and post-processing. Use when a planner is slow in narrow passages, returns jagged paths, tunnels through thin obstacles, or when RRT* never seems to improve. Not for using OMPL through MoveIt; see plan-motions-with-moveit.
license: MIT
metadata:
  subcategory: planning
  technologies: ompl, python, c++
  stage: implement
  level: senior
  environment: any
  tools: ompl, profiler
  outputs: planner implementation, statistical benchmark
  related: plan-motions-with-moveit, generate-smooth-trajectories, solve-inverse-kinematics, implement-grid-and-navmesh-pathfinding
  version: '1.0'
  provenance: original
---

# Implement sampling-based planners

End state: a planner with a measured success rate at a time budget, whose returned edges are valid at a resolution tied to the obstacles.

## Decisions

| Need | Planner |
|---|---|
| Any valid path, quickly, known goal | RRT-Connect with shortcutting. Try this before anything clever |
| Many queries in a static scene | PRM or lazy PRM; the roadmap cost is paid once |
| Better cost with time to spare | Informed RRT* or BIT*, seeded with the RRT-Connect solution |
| Kinodynamic constraints, no steering function | SST or kinodynamic RRT |
| 3 dimensions or fewer | Grid or lattice search, which gives repeatable results and proves failure |

## Workflow

1. **Write the state space first**: distance, interpolation and sampling. Revolute joints without limits wrap, and orientations need uniform quaternion sampling. Uniform Euler angles cluster at the poles.
2. **Weight the metric by workspace effect.** One radian at the shoulder sweeps far more volume than at the wrist. Weights proportional to link reach reduce wasted extensions.
3. **Derive the edge step from geometry.** Pick the smallest obstacle or clearance `d`; the step must move no robot point further than about `d / 2`. Check midpoints first, then quarters: invalid edges fail sooner than with a sweep from one end.
4. **Profile before optimising.** Collision checking typically dominates. Cheap wins, in order: broad phase, checking the links most likely to collide first, caching validity of vertices, and lazy edge evaluation.
5. **For RRT\*, shrink the neighbour radius correctly**: proportional to `(log n / n) ** (1 / dim)`, with the constant above the bound in the paper, and cap it at the steering range. A fixed small radius loses the optimality guarantee; a fixed large one makes each insertion linear in n.
6. **Post-process every result**: random shortcutting for a fixed time, then re-check the whole path at a finer resolution, then smooth.

```python
import math
import random

def shortcut(path, edge_ok, dist, rounds=200, rng=random.Random(0)):
    path = list(path)
    for _ in range(rounds):
        if len(path) < 3:
            break
        i, j = sorted(rng.sample(range(len(path)), 2))
        if j - i < 2:
            continue
        old = math.fsum(dist(a, b) for a, b in zip(path[i:j], path[i + 1:j + 1]))
        if dist(path[i], path[j]) < old and edge_ok(path[i], path[j]):
            del path[i + 1:j]
    return path
```

## Pitfalls

- **A plain k-d tree is wrong on wrapped joints.** Neighbours across the 180 degree seam are missed, and trees refuse to connect. Use a metric tree, or query shifted copies.
- **Too much goal bias traps the tree** behind an obstacle. Begin near 5 percent.
- **These planners cannot report "no path exists".** A timeout and an infeasible problem look the same, so callers need both a time budget and a fallback.
- **RRT\* in 6 or more dimensions converges very slowly.** Within typical budgets, RRT-Connect plus shortcutting often gives a better path. Measure it before committing.
- **Narrow passages are a volume problem**, not an iteration problem. Add bridge or obstacle-based sampling, or shrink collision padding if it closed the gap.
- **One seed proves nothing.** A change that looks 30 percent faster on one run is usually noise.

## Verify

- Run at least 50 seeds per scene. Report success at the time budget, median and 95th percentile time, and path length relative to the best known one.
- Validate every returned path with a separate checker at one fifth of the planning step.
- Include a scene with a rod thinner than the step size, and one that has no solution.
- Execute on a robot only after simulated playback, at reduced speed, with the workspace fenced and the stop circuit tested that day.

## References

- [Sampling-based algorithms for optimal motion planning](https://arxiv.org/abs/1105.1186)
- [Planners available in OMPL](https://ompl.kavrakilab.org/planners.html)
- [Optimal planning in OMPL](https://ompl.kavrakilab.org/optimalPlanning.html)
