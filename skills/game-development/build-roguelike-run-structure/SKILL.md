---
name: build-roguelike-run-structure
description: Structure a roguelike or roguelite run with branching choices, synergy-rich item pools, seeded randomness, difficulty ramp and meta progression. Use when runs feel the same, one build always wins, early luck decides everything, unlocks dilute the item pool, players save-scum rewards, or daily seeds differ between players. Not for map layout; see generate-procedural-dungeons-and-levels.
license: MIT
metadata:
  subcategory: simulation-games
  technologies: any
  stage: design
  level: mid
  environment: any
  tools: run simulator, telemetry
  outputs: run graph, reward tables, seed streams, difficulty tiers
  related: generate-procedural-dungeons-and-levels, balance-games-with-simulation-and-telemetry, build-versioned-save-systems, implement-data-driven-game-content, simulate-game-economies
  version: '1.0'
  provenance: original
---

# Build roguelike run structure

End state: two runs from different seeds ask for different decisions, a skilled player wins far more often than a new one, and every outcome of a run can be reproduced from its seed and choices.

## Workflow

1. **Write the run on one page**: length in minutes, number of decisions, power checks (elites, bosses) and where a player may recover. Start at 20 to 45 minutes for action and 45 to 90 for turn-based games; a loss late in a two-hour run stops people coming back.
2. **Offer a choice of three, plus a decline.** Selection turns bad luck into a decision. Declining needs a small reward, so that a thin build remains possible.
3. **Let players see ahead.** Showing the next few nodes and their type makes routing a skill. Hidden random events may surprise but should not kill a healthy run.
4. **Design pools around interactions.** Tag each item with what it *produces* and what it *consumes* (burn, discard, shields). Check that every tag has several of each, or an archetype cannot be completed.
5. **Control the odds quietly:**
   - Rarity weights rise the longer no rare has appeared.
   - No duplicates inside one offer, and unique items leave the pool.
   - Guarantee at least one way to deal with each boss's check before it arrives.
6. **Derive one random stream per purpose** (map, card rewards, shop, combat), each persisted with its counter. An extra attack in a fight must not change the next shop.
7. **Save after each decision, before showing the result.** Roll rewards when the node is *entered* and store them, so that quitting gains nothing.
8. **Add difficulty in named steps** after the first win, each changing one rule. New rules are more interesting than larger health bars.

## Meta progression

| Kind | Effect | Use when |
|---|---|---|
| Unlock variety (new characters, cards) | Teaches the game in portions | Always reasonable |
| Permanent power | Wins come from hours rather than skill | You want guaranteed progress; cap it |
| Knowledge and story | Failure still moves something forward | Narrative games |

Unlocks **dilute**: adding 40 new items to a pool of 80 cuts the chance of finding any given partner by a third. Add in sets that support one another.

## Pitfalls

- **Winning is decided in the first ten minutes.** If win rate conditional on the first rare is more than double the average, early choices are too strong, or later ones too weak.
- **Snowballing in both directions.** Health as the only resource carried between fights punishes a beginner twice. Provide one restoration point per act.
- **"+5% damage" items.** Nobody changes their plan for them. An item earns its place if it alters which other items you want.
- **Infinite combos.** Decide whether these are a reward or a fault. Cap the loop by time or triggers so they cannot freeze the game.
- **Seeds shared across versions** break without warning when content changes. Show the version beside the seed and lock dailies to one build.
- **Language-standard shuffles and distributions** vary by platform. Implement shuffle, integer range and weighted pick yourself.

## Verify

- Two machines on different platforms, given the same seed and choice log, reach the same final state.
- Kill the process at every point of a node. On return, the offers are the same.
- Simulate 10,000 runs with a random and a greedy policy: the greedy one should win several times as often, otherwise choices do not matter.
- Across 200 human runs list the ten most frequent final builds. If one accounts for more than about a fifth of wins, look into it.
- Watch testers at reward screens. An instant pick each time means the choice is false.

## References

- [How Slay the Spire's developers use data](https://www.gamedeveloper.com/design/how-i-slay-the-spire-i-s-devs-use-data-to-balance-their-roguelike-deck-builder)
- [Slay the Spire: metrics driven design and balance](https://gdcvault.com/play/1025731/-Slay-the-Spire-Metrics)
