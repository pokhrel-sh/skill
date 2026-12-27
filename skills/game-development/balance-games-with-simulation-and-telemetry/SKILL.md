---
name: balance-games-with-simulation-and-telemetry
description: Balance weapons, characters, cards and difficulty using fast simulation before release and correctly segmented play data after it. Use when one weapon dominates, forum opinion contradicts win rates, a nerf had no effect, a level has a quit spike, or you must decide whether a 53% win rate is a problem. Not for currencies and prices; see simulate-game-economies.
license: MIT
metadata:
  subcategory: production
  technologies: any, python
  stage: optimize
  level: senior
  environment: any
  tools: python, headless simulator, analytics warehouse
  outputs: matchup matrix, telemetry events, balance change log
  related: simulate-game-economies, automate-game-playtesting, build-roguelike-run-structure, design-event-tracking-plans, compare-models-statistically
  version: '1.0'
  provenance: original
---

# Balance games with simulation and telemetry

End state: each change names a hypothesis, the metric that should move and by how much, and the data afterwards either confirms it or leads to a revert.

## Workflow

1. **Write down the goal.** Balance can mean equal win rates, many viable builds, or a certain difficulty curve; these conflict. For most games "no option is always right" matters more than equality.
2. **Calculate the basics before simulating**: time to kill at each range *including reload and misses*, damage per resource, effective health. Breakpoints dominate: 34 damage kills 100 health in three hits and 33 needs four, so a 3% change can be a 33% change.
3. **Simulate matchups headless** with simple scripted policies at two or three skill levels. Produce a matrix, and look for rows that beat everything and columns that lose to everything.
4. **Log decisions, not just results**: what was *offered*, what was picked, skill rating, patch, map, team size, duration and outcome.
5. **Judge by several measures together:**

   | Pick rate | Win rate | Reading |
   |---|---|---|
   | High | High | Too strong |
   | High | Average | Popular, or strong but used by everyone, including beginners |
   | Low | High | Specialists only, or hidden strength: do not buff |
   | Low | Low | Weak, or unclear how to use |

6. **Change one lever per item**, in a noticeable size (start near 10%), with frequent small releases rather than one large overhaul.
7. **Compare to a control**: the same measure for unchanged items, over the same dates.

## Statistics that prevent wrong nerfs

- For a win rate near 50%, ±1 percentage point at 95% confidence needs about 9,600 games; ±3 points needs about 1,070.
- **Segment by skill.** An item can be average overall while winning 45% for beginners and 58% for experts. Decide which group the change is for.
- **Mirror matches pull towards 50%.** If both sides use it, an overpowered pick looks normal. Exclude mirrors.
- **Survivorship.** Late-game cards appear in winning decks because losing runs never saw them. Condition on the floor at which it was offered.
- **Many comparisons.** Among 200 items, about ten will differ "significantly" by chance at the 5% level. Shrink estimates toward the mean, or demand persistence over two patches.

## Pitfalls

- **Bots that play badly in one style** favour simple weapons. Use simulation to rank changes and find degenerate cases, not to predict human win rates.
- **Balancing perception with numbers alone.** A weapon that kills from hiding feels unfair at a 48% win rate. Fix clarity, sound and counterplay instead.
- **Nerfing the symptom.** The shotgun may dominate because the maps are all corridors.
- **New content looks weak in week one and strong in week three** as players learn. Wait for the curve to flatten unless it breaks the game.
- **Dynamic difficulty that players can detect** gets exploited or resented. Keep it subtle, or announce it.
- **Quit spike read as "too hard".** Check time of day, crash logs and session length first.

## Verify

- Before release, predict the change in pick and win rate in writing; compare after about two weeks.
- Rerun the simulated matrix in CI on data changes, and flag any cell which moves by more than a set margin.
- Watch five matches at each skill level involving the item. The story in the video should agree with the table.
- Confirm that telemetry totals match the server's match count within 1%; missing data is rarely random, because crashes and rage quits vanish first.

## References

- [Slay the Spire: metrics driven design and balance](https://gdcvault.com/play/1025731/-Slay-the-Spire-Metrics)
- [How Slay the Spire's developers use data](https://www.gamedeveloper.com/design/how-i-slay-the-spire-i-s-devs-use-data-to-balance-their-roguelike-deck-builder)
- [Red Blob Games: damage roll distributions](https://www.redblobgames.com/articles/probability/damage-rolls.html)
