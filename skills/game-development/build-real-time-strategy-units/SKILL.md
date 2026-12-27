---
name: build-real-time-strategy-units
description: Build responsive RTS unit control with selection, command queues, formations, target acquisition and combat for hundreds of units. Use when units ignore orders, clump into a line, chase forever, waste shots on dying enemies, block each other at ramps, or feel sluggish after a click. Not for synchronising multiplayer; see build-deterministic-lockstep, and not for avoidance maths; see implement-steering-and-crowds.
license: MIT
metadata:
  subcategory: simulation-games
  technologies: any, unity, unreal engine, godot
  stage: implement
  level: senior
  environment: any
  tools: debug drawing, profiler
  outputs: command system, formation movement, targeting rules, control feel tests
  related: implement-steering-and-crowds, implement-grid-and-navmesh-pathfinding, build-deterministic-lockstep, build-utility-ai-and-goap, build-behavior-trees
  version: '1.0'
  provenance: original
---

# Build real-time strategy units

End state: each click is answered within a frame, groups arrive together in a sensible shape, and a player can predict what every unit will do when left alone.

## Workflow

1. **Model orders as data in a queue**: move, attack target, attack-move, patrol, hold, stop, use ability. Shift appends, and anything else replaces. A unit always runs exactly one order, so its behaviour can be read out in a debug label.
2. **Separate the player's order from automatic behaviour.** An explicit move is *never* interrupted by an enemy in range; attack-move is. Breaking that rule is the most common cause of "units don't listen".
3. **Give feedback before results.** Selection ring, marker and voice play in the click's own frame, even if the path is still being computed. Units begin to turn at once in the straight-line direction.
4. **Move groups with one plan**: one path or flow field from the group's centre, then an offset slot for each unit.
   - Assign slots by sorting along the axis across the direction of travel, so paths do not cross.
   - Clamp slots that land on unwalkable ground or across a cliff back to the reachable area.
   - If the target lies *inside* the group, gather at the point instead of keeping the formation; players use this to compress an army.
5. **Match speeds only within formation orders.** Slow units holding back fast ones on an ordinary move feels like a fault.
6. **Acquire targets on a stagger**, every 200 to 400 ms per unit through the spatial grid. Score by threat, range, bonus damage and *damage already in flight*.
7. **Leash automatic chases** to a distance from where the unit stood, then return it.
8. **Expose attack timing**: wind-up, damage point, backswing. Letting a move order cancel the backswing but not the damage makes skilful play possible.

## Decisions

| Conflict | Rule to start from |
|---|---|
| Idle ally blocks the path | It steps aside and returns; units on hold never do |
| Units stuck at a ramp | After 1 to 2 s without progress, repath with local occupancy as cost |
| Mixed selection receives an ability | Only units that have it act; the nearest one for single-cast |
| Click lands on the edge of a unit and ground | Prefer the enemy, with a pick radius larger than the model |

## Pitfalls

- **Overkill.** Forty ranged units kill the front target and waste a volley. Subtract pending projectiles from its health when scoring.
- **Target flicker** between equal enemies makes turrets twitch and shots reset. Keep the current one unless another is clearly better.
- **Range measured centre to centre.** Large units appear to be in range and are not. Subtract both radii.
- **Box selection of everything.** Exclude buildings and, by default, workers when soldiers are inside the box.
- **Attack animation drives damage.** At low frame rate or off-screen the event may come late. Damage belongs to the simulation tick; the animation follows it.
- **All units rethinking on the same tick** after a group order. Spread it over several ticks.
- **Fog of war checked after acquisition**, so units reveal hidden enemies by turning toward them.

## Verify

- Order a move out of combat with 100 units under fire. All leave, with none turning back.
- Record the time from click to first visible response, and from click to first movement, with 300 units selected.
- Send mixed groups through a ramp, a bridge and an L-shaped corridor. Film from above, looking for crossing paths, traffic jams and stragglers.
- Fight mirrored armies 200 times: neither side wins more than chance allows, or update order favours one player.
- Hand it to an RTS player for ten minutes and note each time they repeat a click. Each repeat marks missing feedback.

## References

- [Crowd pathfinding and steering using flow field tiles](https://www.gameaipro.com/GameAIPro/GameAIPro_Chapter23_Crowd_Pathfinding_and_Steering_Using_Flow_Field_Tiles.pdf)
- [1500 Archers on a 28.8](https://www.gamedeveloper.com/programming/1500-archers-on-a-28-8-network-programming-in-age-of-empires-and-beyond)
