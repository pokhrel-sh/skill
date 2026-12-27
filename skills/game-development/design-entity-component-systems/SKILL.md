---
name: design-entity-component-systems
description: Design or select an entity component system, covering storage layout, entity handles, structural changes, system order and events. Use when choosing archetype versus sparse-set storage, evaluating EnTT, Flecs or Bevy, replacing deep inheritance trees, or when iteration crashes because components were added mid-loop. Not for Unity Entities specifics; see build-unity-dots-ecs-systems.
license: MIT
metadata:
  subcategory: core-systems
  technologies: any, cpp, rust
  stage: design
  level: senior
  environment: any
  tools: profiler
  outputs: ecs choice, component model, system schedule
  related: build-unity-dots-ecs-systems, optimize-cpp-cache-locality, build-versioned-save-systems, build-deterministic-lockstep
  version: '1.0'
  provenance: original
---

# Design entity component systems

End state: a component model derived from real queries, stale entity handles that are detected instead of dereferenced, and structural changes that happen only at declared points.

## Decisions

**Do you need one?** ECS pays when objects are combinations of many optional features, or when thousands share the same per-frame work. For 200 unique objects with bespoke behaviour, composition with ordinary objects is easier to debug.

| | Archetype tables (Flecs, Bevy default, Unity) | Sparse sets (EnTT, Bevy opt-in) |
|---|---|---|
| Iterating many components together | Fastest, contiguous columns | Extra lookup per additional component |
| Adding or removing a component | Moves the whole entity's row | Constant and cheap |
| Fits | Stable composition, bulk simulation | Status effects and tags that toggle often |
| Failure mode | Many near-empty tables | Random access when joining several sets |

Write your own only as a learning exercise or when a platform rules libraries out; schedulers, queries and tooling take far longer than storage.

## Workflow

1. **Write the queries first.** List the ten hottest systems with the components each reads and writes. Split a component when two systems touch disjoint halves; merge those always used together.
2. **Use generational handles**: index plus generation, for example 32 bits each. Destroying increments the generation, so an old handle fails its check. With only 8 generation bits, one heavily reused slot wraps after 256 reuses and a stale handle becomes valid again.
3. **Defer structural changes.** Record create, destroy, add and remove in a command buffer, and flush it between system stages. Fix the playback order for determinism.
4. **Order systems explicitly** by data dependency: input, AI, movement, physics, damage, death, presentation. Declare read and write sets so the scheduler can run disjoint ones in parallel and reject ambiguous pairs.
5. **Choose an event form**: a queue cleared each tick for transient facts (`DamageEvent`), and a component for lasting state (`Burning`). Do not spawn an entity per event in an archetype store.
6. **Model relationships as handles** plus a cleanup rule (cascade, orphan or forbid). Most ECS bugs in production are parents that died first.
7. **Keep big or cold data out**: meshes, strings and paths belong in resource tables referenced by ID.

## Pitfalls

- **Adding a component inside its own iteration** relocates the row being read. It may work for months, until a column reallocates.
- **Swap-remove changes iteration order**, so outcomes depend on deletion history. Sort by a stable ID wherever order matters, including replays and lockstep.
- **Tag explosion.** Twelve independent boolean tags can produce thousands of archetypes. Use a bitfield or enable bits for flags that change often.
- **One-frame lag between systems.** A consumer that runs before its producer sees yesterday's data. It looks like input latency.
- **Logic hidden in component methods or constructors** brings inheritance back and defeats scheduling.
- **Putting everything in.** Menus, quests and game flow are singletons with state machines, and gain nothing from being entities.

## Verify

- Benchmark the ten recorded queries at target and ten times target entity counts, against a plain array-of-structs loop.
- Create and destroy a million entities at random while holding old handles; every stale access is detected.
- Run with parallel scheduling on and off. State hashes match after 10,000 ticks.
- Print archetype count and average rows per table in a real level.
- Inspect one entity live: a developer can list its components and see which system last wrote each.

## References

- [ECS FAQ](https://github.com/SanderMertens/ecs-faq)
- [Flecs documentation](https://www.flecs.dev/flecs/)
- [EnTT entity component system guide](https://github.com/skypjack/entt/wiki/Entity-Component-System)
- [Bevy component storage](https://docs.rs/bevy/latest/bevy/ecs/component/trait.Component.html)
