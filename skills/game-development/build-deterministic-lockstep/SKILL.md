---
name: build-deterministic-lockstep
description: Synchronise thousands of units by sending only player commands and running an identical simulation on every machine, with checksums and desync reports. Use when an RTS or simulation has too much state to replicate, "out of sync" errors appear after minutes, replays diverge between builds or CPUs, or one slow player stalls everyone. Not for twitch action with two players; see build-rollback-netcode.
license: MIT
metadata:
  subcategory: multiplayer
  technologies: any, cpp, csharp
  stage: design
  level: staff
  environment: game client, cross-platform
  tools: state hashing, compiler flags
  outputs: command scheduler, deterministic simulation rules, desync tooling
  related: build-rollback-netcode, build-real-time-strategy-units, implement-fixed-timestep-loops, build-factory-automation-games, design-entity-component-systems
  version: '1.0'
  provenance: original
---

# Build deterministic lockstep

End state: traffic depends on player actions rather than unit count, every machine computes the same hash each turn, and any divergence yields the first differing tick and field.

## Workflow

1. **Schedule commands into the future.** An order issued in turn *n* runs in turn *n+2*, so it can arrive everywhere first. Age of Empires used turns of about 200 ms with this offset. Adapt the turn length to the slowest ping and frame rate.
2. **Hide the delay locally.** Play the acknowledgement voice, marker and selection flash immediately. Players accept a unit that moves 300 ms later if something answers at once.
3. **Split simulation and view strictly.** The simulation never reads camera, frame time, locale, audio or UI. The view never writes to it. A separate RNG for each, always.
4. **Choose number rules:**

   | Option | Cost |
   |---|---|
   | Integers or fixed point | Slower to write; safe on every platform |
   | Floats, one binary and one CPU family | Cheap; no cross-play |
   | Floats across compilers | Disable fast-math and contraction (`-ffp-contract=off`), and supply your own `sin`, `cos`, `atan2` |

   `sqrt` is correctly rounded by IEEE 754; the C library's trigonometry is not specified to the last bit and differs between vendors.
5. **Fix every iteration order.** Sort by stable entity ID before any loop with side effects. Give sorts a complete tie-break: `std::sort` is unstable and implementations order equal elements differently.
6. **Hash per subsystem each turn** (RNG, units, economy, pathing) and exchange the hashes. A single whole-world hash only tells you that it broke.
7. **Record commands and seed.** That is your replay, your bug report and your regression test at once.

## Pitfalls

- **Hash containers.** Iteration order of `unordered_map` depends on the library and history; .NET randomises string hash codes per process. Use sorted arrays or insertion-ordered maps.
- **Pointers or addresses in ordering**, for example a set of pointers. Correct on every run of one machine, and wrong between two.
- **Local-only code paths**: "if this is my unit, reveal fog" run inside the simulation. The most frequent cause in practice.
- **Multithreaded accumulation** of floats: addition is not associative. Have jobs write to per-entity slots and merge in ID order.
- **Late joining** requires a full state transfer that includes every hidden timer; reconstruct from the save system and compare hashes at once.
- **Map hacks are inherent.** Every client holds the full state, so fog of war is only drawing. If hidden information has competitive value, use server authority.
- **A patch breaks all replays.** Store the build ID and refuse or archive old ones.

## Verify

- Run two instances in one process from the same seed and command log, on different thread counts, comparing hashes every tick for hours.
- Repeat on each platform and compiler pair you ship, in both debug and release builds.
- Deliberately alter one unit's health on one client. The report names the tick, the subsystem and the unit.
- Play a full match with one client limited to 15 FPS and another at 250 ms ping; watch whether the pace remains tolerable for the rest.

## References

- [1500 Archers on a 28.8](https://www.gamedeveloper.com/programming/1500-archers-on-a-28-8-network-programming-in-age-of-empires-and-beyond)
- [Deterministic lockstep](https://gafferongames.com/post/deterministic_lockstep/)
- [Floating point determinism](https://gafferongames.com/post/floating_point_determinism/)
- [Box2D: cross-platform determinism](https://box2d.org/posts/2024/08/determinism/)
