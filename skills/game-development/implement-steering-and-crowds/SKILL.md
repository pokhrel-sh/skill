---
name: implement-steering-and-crowds
description: Make many agents move together without overlapping, jittering or jamming, using steering forces, reciprocal avoidance and arrival rules. Use when units vibrate at a destination, two characters mirror each other in a doorway, avoidance pushes NPCs off ledges or through walls, a crowd never settles, or separation costs more than the rest of the AI. Not for finding the route; see implement-grid-and-navmesh-pathfinding.
license: MIT
metadata:
  subcategory: ai
  technologies: any, unity, unreal engine, godot, recast detour
  stage: implement
  level: senior
  environment: any
  tools: debug drawing, profiler
  outputs: movement layer, avoidance settings, crowd stress scenes
  related: implement-grid-and-navmesh-pathfinding, build-real-time-strategy-units, implement-collision-detection-broadphase, build-unity-dots-ecs-systems, avoid-dynamic-obstacles
  version: '1.0'
  provenance: original
---

# Implement steering and crowds

End state: agents pass each other smoothly, come to rest within a second or two of arriving, never leave walkable ground, and avoidance cost grows with neighbours rather than with the square of the population.

## Decisions

| Situation | Technique |
|---|---|
| Fish, birds, swarms with no hard contact | Boids: separation, alignment, cohesion |
| Up to a few hundred walkers sharing corridors | Reciprocal velocity avoidance (ORCA/RVO), usually the engine's own |
| Hundreds going to one place | Flow field for direction, plus light separation |
| Dense packing, such as a horde at a wall | Position-based push-out; velocity avoidance has no feasible solution there |

## Workflow

1. **Layer it**: path gives a *preferred velocity*, avoidance adjusts it, the mover clamps acceleration and turn rate, collision has the last word. Avoidance must never write positions.
2. **Combine forces by priority, not by sum.** Spend a fixed acceleration budget on wall avoidance first, then separation, then seek. A plain weighted sum lets opposing forces cancel, so an agent walks into the wall it was steering around.
3. **Bucket neighbours in a uniform grid** with cell size equal to the query radius, and cap at the nearest 8 to 12. Beyond that the extra neighbours cost time without changing the result much.
4. **Choose one time horizon per obstacle type**: start near 2 s for agents and 0.5 s for walls. Long horizons make agents timid in doorways; short ones make them swerve at the last moment.
5. **Break symmetry.** Two agents meeting head-on with equal options pick mirrored sides for ever. Bias everyone to one side, or perturb the preferred velocity by a small seeded amount.
6. **Define group arrival.** An agent stops when it reaches its slot, *or* when it touches a stopped agent of the same order near the goal. Without the second rule the last units push for ever at an occupied point.
7. **Lower the rate, not the quality.** Update avoidance at 10 to 20 Hz in staggered groups and integrate every tick.

## Engine specifics

- **Unity**: `avoidancePriority` is 0 to 99 and *lower* numbers win; agents ignore those with less important priority. Give idle units a more important value than walkers and walkers flow around them.
- **Godot**: `avoidance_enabled` is off by default. Assign `velocity`, then move with the vector from the `velocity_computed` signal, or avoidance has no effect.
- **Unreal**: RVO in the Character Movement Component knows nothing about the navmesh and can push characters off it. The Detour Crowd controller does respect it. Never enable both on one character.

## Pitfalls

- **Half-reciprocal crowds.** ORCA assumes both sides take half of the correction. The player and scripted movers do not, so register them as non-cooperating obstacles, or agents clip them.
- **Path replanning that fights avoidance.** Being nudged off the path triggers a new path, which changes the preferred velocity. Replan on corridor exit only.
- **Facing taken from velocity** spins characters near zero speed. Hold the last heading below a threshold, about 10% of walk speed.
- **Feet sliding** appears when avoidance slows a unit but its walk animation does not. Drive playback from actual speed.
- **Different radii for navmesh and avoidance** let wide units choose gaps they cannot use.

## Verify

- Stage the classic failures on screen: head-on pair, four-way crossing, 100 agents exchanging places on a circle, 200 through one door. Watch each at normal speed.
- Record summed speed after arrival. It falls to zero instead of levelling off.
- Count overlapping pairs and off-navmesh positions per tick over five minutes.
- Double the population in the same density: cost should about double, not quadruple.

## References

- [Steering Behaviors for Autonomous Characters](https://www.red3d.com/cwr/steer/gdc99/)
- [Optimal Reciprocal Collision Avoidance](https://gamma.cs.unc.edu/ORCA/)
- [Godot: Using NavigationAgents](https://docs.godotengine.org/en/stable/tutorials/navigation/navigation_using_navigationagents.html)
- [Unity NavMeshAgent.avoidancePriority](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/ai/navmeshagent/avoidancepriority)
