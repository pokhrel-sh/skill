---
name: build-factory-automation-games
description: Build belts, inserters, machines, power and fluids that stay exact and fast with hundreds of thousands of items. Use when a big factory drops below 60 updates per second, belts lose or duplicate items at junctions, throughput depends on build order, identical blueprints behave differently, or splitters are unfair. Not for citizens and services; see build-city-and-management-simulations.
license: MIT
metadata:
  subcategory: simulation-games
  technologies: any, cpp, csharp
  stage: implement
  level: senior
  environment: any
  tools: profiler, headless simulation
  outputs: belt data structure, update graph, throughput tests, item conservation check
  related: build-city-and-management-simulations, build-deterministic-lockstep, optimize-cpp-cache-locality, implement-fixed-timestep-loops, design-entity-component-systems
  version: '1.0'
  provenance: original
---

# Build factory automation games

End state: a machine's output depends only on its inputs and recipe, items are never created or lost, and most of a large idle or saturated factory costs nothing per tick.

## Workflow

1. **Make items data, not objects.** A belt item is a type and a gap. Rendering reads positions from the belt; nothing in the simulation has a transform.
2. **Merge consecutive belt tiles into one transport line** and store the *distance between neighbours* rather than positions. A freely flowing or a fully blocked line then changes one or two numbers per tick no matter how many items it carries. Factorio took this step in 0.15.

   ```text
   tick(line):
       if head_gap > 0:        head_gap -= min(speed, head_gap)      # everything moves
       else:                   shrink first non-minimal gap behind   # compress the queue
       tail_gap grows by the distance the last item moved
   ```

   Cache the index of the first compressible gap, or saturated belts scan all items.
3. **Use integers for distance and time** (for example 256 sub-units per tile, progress in ticks). Rates such as 7.5 items per second must be exact over hours.
4. **Update in two phases**: every entity decides from last tick's state, then all transfers are applied. If not, a chain of inserters is faster when built from left to right.
5. **Sleep and wake.** An assembler with no input or a full output leaves the active list and registers on the belt or chest that would wake it. In a mature factory most entities sleep.
6. **Solve networks as wholes.** Power satisfaction is supply divided by demand for each connected grid, computed once; machines read the ratio. Merge with union-find on placement, and rebuild only the affected network on removal.
7. **Render in instanced batches** with item positions computed on the GPU from line, gaps and time where the view is far out.

## Decisions

- **Fluids**: per-pipe flow looks alive but depends on order and is slow in long lines. Treating a connected pipe network as one shared tank is predictable; add a throughput limit by length if distance should matter.
- **Splitters**: alternate per item type and lane with a stored toggle. Random choice gives visible imbalance and breaks replays.
- **Ratios for players**: choose recipe times so common ratios are small whole numbers, unless awkward ratios are the puzzle.

## Pitfalls

- **Closed loops of belt** have no head. Break the cycle at a fixed tile, or a full loop stops for ever while half empty.
- **Splitting a line under an inserter** when the player removes a tile: re-home every sleeping listener, or machines stop until rebuilt.
- **Items that straddle two lines** at side-loading are the classic place for duplication. One owner per item, moved in the apply phase only.
- **Sleepers that miss their wake event** look like a jam that a rebuild cures. Add a debug mode that updates everything and compares it with the sleeping version.
- **Interpolated item drawing** keeps sliding after the line has stopped. Interpolate from the actual movement of the last tick, not from nominal speed.

## Verify

- Conservation test: total created minus consumed equals the sum in all belts, hands, machines and chests, checked each tick of a random build-and-destroy bot.
- Build the same blueprint in 20 random orders. Production over 10 simulated minutes is identical.
- Measured throughput of each belt tier equals its tooltip exactly over 100,000 ticks.
- Load a stress save (500,000 items) and compare tick time when flowing, when saturated and when starved.
- Look at a side-load, a splitter and an underground entrance in slow motion for overlapping or popping items.

## References

- [Factorio: belt optimisation](https://www.factorio.com/blog/post/fff-176)
- [Factorio: optimisations in 2.0](https://factorio.com/blog/post/fff-421)
