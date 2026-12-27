---
name: generate-procedural-dungeons-and-levels
description: Generate dungeons and levels that are always completable, reproducible from a seed and visibly varied, by combining a mission graph, a layout algorithm and validators. Use when random maps have unreachable rooms, keys spawn behind their own door, levels feel samey, wave function collapse keeps failing, or a seed gives a different map after an update. Not for landscapes; see generate-procedural-terrain.
license: MIT
metadata:
  subcategory: worlds
  technologies: any
  stage: implement
  level: mid
  environment: any
  tools: map image dumps, batch generation
  outputs: generator, validators, seed regression set
  related: generate-procedural-terrain, build-roguelike-run-structure, build-modular-environment-kits, implement-grid-and-navmesh-pathfinding, test-time-and-randomness-deterministically
  version: '1.0'
  provenance: original
---

# Generate procedural dungeons and levels

End state: ten thousand seeds produce ten thousand completable levels, each passes measurable pacing limits, and a seed in a bug report reproduces the exact map.

## Decisions

| Want | Method |
|---|---|
| Rooms and corridors with controlled flow | Graph first, then place rooms; add 10 to 15% extra edges for loops |
| Handmade quality | Authored room templates joined at sockets, as in Spelunky or most action roguelikes |
| Caves | Cellular automata: about 45% walls, 4 to 5 smoothing passes, keep the largest region |
| Texture-like tilings from an example | Wave function collapse, with global rules supplied separately |
| Fast, even subdivision | Binary space partitioning; it looks artificial without post-processing |

Wave function collapse enforces only local adjacency. It knows nothing of "one exit" or "reachable", so never let it own progression.

## Workflow

1. **Generate the mission before the map.** Build a graph of start, locks, keys, optional branches and boss. Place each key in a node reachable without passing its own lock, so solvability follows from construction.
2. **Embed the graph in space**, largest rooms first, and backtrack or restart when a room does not fit. A restart from a derived seed is often simpler than clever repair.
3. **Populate by path distance**, not by chance per room: difficulty, loot and rest points follow a curve over the critical path.
4. **Validate** with hard rules (all required nodes reachable with the abilities held at that time, corridor width at least the largest agent, minimum distance from start to exit) and soft scores.
5. **Reject and retry with a cap**, for example 50 attempts from `hash(seed, attempt)`, then fall back to a handmade level. An unlimited loop will eventually hang on a player's machine.
6. **Isolate randomness.** Give layout, enemies, loot and decoration separate streams derived from the seed and a *name*:

   ```python
   import hashlib
   import random

   def stream(seed: int, name: str) -> random.Random:
       digest = hashlib.sha256(f"{seed}:{name}".encode()).digest()
       return random.Random(int.from_bytes(digest[:8], "little"))
   ```

   Then an extra torch does not move every monster.

## Pitfalls

- **Pure tree layouts** force players to walk back through empty rooms. Loops, one-way drops and shortcuts are the cheapest improvement to feel.
- **Variety in numbers, sameness to the eye.** Players notice silhouette, landmark, lighting and rhythm, not wall positions. Give each floor one feature found nowhere else.
- **Doors aligned by cell but not by collision or navmesh.** Build the navmesh from the assembled level and test traversal on that.
- **Engine or language RNG as the seed contract.** `rand()`, `System.Random` and standard library distributions can change between versions or platforms. Ship your own small generator.
- **Generating with the frame clock or thread timing** as an input. Everything has to come from the seed.
- **Content updates change old seeds.** Store the generator version with the seed, and freeze daily-challenge seeds to it.

## Verify

- Batch-generate 10,000 seeds headless. Zero hard failures; report the distribution of critical path length, dead ends and retries.
- Lay out 50 thumbnails as a contact sheet and look. If you cannot tell them apart, neither can players.
- Walk ten random levels in the game itself at player height; plan views hide cramped rooms and blocked sight lines.
- Keep 100 seeds with map hashes in CI, so that an unintended change of output is caught.

## References

- [Wave Function Collapse explained](https://www.boristhebrave.com/2020/04/13/wave-function-collapse-explained/)
- [WaveFunctionCollapse reference implementation](https://github.com/mxgmn/WaveFunctionCollapse)
- [Cellular automata map generation](https://www.gridsagegames.com/blog/2014/06/mapgen-cellular-automata/)
