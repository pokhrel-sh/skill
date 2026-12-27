---
name: build-city-and-management-simulations
description: Build city builders, tycoons and colony sims with agents, resource flows and overlays that scale to tens of thousands of residents and explain themselves. Use when the simulation slows as the city grows, traffic all picks one road, the economy collapses for no visible reason, citizens oscillate between jobs, or speed-up changes the results. Not for belts and machines; see build-factory-automation-games.
license: MIT
metadata:
  subcategory: simulation-games
  technologies: any
  stage: design
  level: senior
  environment: any
  tools: profiler, headless simulation
  outputs: tick schedule, zone and network model, explanation overlays, long-run tests
  related: build-factory-automation-games, build-utility-ai-and-goap, simulate-game-economies, simulate-road-traffic, implement-fixed-timestep-loops
  version: '1.0'
  provenance: original
---

# Build city and management simulations

End state: update cost is spread evenly and known per resident, running at triple speed gives the same city as normal speed, and the player can always find the reason for a problem within two clicks.

## Decisions

| Question | Agent for each person | Aggregates per building or zone |
|---|---|---|
| Choose when | Following individuals is the appeal (colony sims, up to a few hundred with deep behaviour) | Population is scenery and statistics |
| Cost grows with | People times decisions | Buildings |
| Common hybrid | Real households and jobs as records, with walkers and cars spawned near the camera to illustrate the flows | |

Be honest about the hybrid: if a clicked citizen vanishes round the corner, players stop believing in any of them.

## Workflow

1. **Give each system its own period** and stagger it. Movement every tick, needs every few seconds, land value and taxes daily. Update 1/N of the entities per tick, selected by `id % N`, so there is no spike at midnight.
2. **Exchange through ledgers.** Buildings reserve goods, workers and vehicles before a trip starts. Without reservations ten trucks drive to one crate and nine come back empty.
3. **Represent roads as a graph of segments** and cache routes by origin and destination *segment*. Invalidate by region version when a road changes, instead of dropping the entire cache.
4. **Feed congestion back slowly.** Path cost uses a smoothed travel time, updated over minutes, and vehicles keep their route once chosen. Instant feedback makes all traffic switch between two roads together.
5. **Compute coverage as fields**: service, pollution and desirability spread over the grid or network by flood fill when a source changes, and are read in constant time.
6. **Record causes along with values.** Happiness is stored as a list of named contributions (`noise -8, school +5`). The tooltip, the overlay and your debugging then all read the same data.
7. **Simulate at higher speed by running more ticks**, never larger ones.

## Feedback loops

- Draw the loop diagram for population, jobs, income and services. Every reinforcing loop needs a delay or limit that the player can see coming.
- Death spirals are normal: low income, cut services, people leave, lower income. Give warning at the *first* step and leave one recovery tool, such as a loan, that works when broke.
- Entities created together age together. A district built in one afternoon will retire, die or burn out in one wave, so randomise ages at spawn.

## Pitfalls

- **Best-choice jobs and homes** cause mass migration whenever a rank changes. Require a clear improvement (start at 20%) and a cooldown before moving.
- **Searching all buildings for the nearest shop** for every citizen. Search outward on the network and stop at the first with free capacity, or assign in batches.
- **Money in floats.** Use integers in the smallest unit; running totals over 100 in-game years drift visibly.
- **Averages in the interface.** "Average commute 12 min" conceals the district with 60. Show the worst decile, on the map.
- **Undo missing for construction.** Players experiment more when a wrong road costs nothing within the first moments.

## Verify

- Run a scripted city headless for 50 in-game years at 1x and at maximum speed. State hashes match at the same tick.
- Plot tick time against population from 1,000 to the target; it stays linear and free of periodic peaks.
- Remove power, water or jobs in turn. Recovery is possible within the design's time limit, and an on-screen warning came before the decline.
- Sit with a new player when something goes wrong and ask why it happened. If they cannot answer, the overlay has failed, not the player.

## References

- [Game Programming Patterns: Update Method](https://gameprogrammingpatterns.com/update-method.html)
- [Factorio: optimisations by sleeping idle entities](https://factorio.com/blog/post/fff-421)
- [Amit's notes on path costs and movement](https://theory.stanford.edu/~amitp/GameProgramming/MovementCosts.html)
