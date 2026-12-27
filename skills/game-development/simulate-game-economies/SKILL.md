---
name: simulate-game-economies
description: Model a game's currencies, items, faucets and sinks as a simulation to predict inflation, progression time and exploits before players do. Use when players hoard gold with nothing to buy, prices inflate each week, a crafting loop makes infinite money, the grind is too long, or drop rates feel unfair. Not for tuning combat numbers; see balance-games-with-simulation-and-telemetry.
license: MIT
metadata:
  subcategory: simulation-games
  technologies: any, python
  stage: design
  level: mid
  environment: any
  tools: python, spreadsheet
  outputs: economy model, sink and faucet table, progression curves, loop checks
  related: balance-games-with-simulation-and-telemetry, build-inventory-and-item-systems, implement-data-driven-game-content, operate-live-game-events, build-monte-carlo-simulations
  version: '1.0'
  provenance: original
---

# Simulate game economies

End state: for each currency you can plot expected wealth by hours played for casual and heavy players, each faucet has a sink that grows with it, and no cycle of trades produces value from nothing.

## Workflow

1. **List every faucet, sink, converter and store** with a rate *per hour of play*. Kills, quests, daily logins and vendor sales are faucets. Repairs, fees, consumables and cosmetics are sinks. Trading between players is neither, apart from its tax.
2. **Price by time.** Fix one anchor, such as "a common sword costs 20 minutes of ordinary play at level 10", and derive prices from hourly income. Prices invented without that anchor cannot be checked.
3. **Simulate archetypes, not an average.** Model at least casual (4 h a week), regular (12 h) and extreme (50 h), with their differing efficiency. The extreme group sets market prices and finds the exploits.

   ```python
   def simulate(hours, income, sinks, rng):
       gold, history = 0.0, []
       for h in range(hours):
           level = 1 + h ** 0.6
           gold += income(level) * rng.lognormvariate(0, 0.25)
           for cost, wants in sinks:
               if gold >= cost(level) and wants(h, rng):
                   gold -= cost(level)
           history.append(gold)
       return history
   ```

4. **Plot the wealth percentiles over hours.** A healthy soft currency levels off or saws around a target. A line that keeps climbing means its sinks are optional or one-off.
5. **Search for positive loops.** Build a graph of all conversions (buy, craft, dismantle, sell, trade in) with the best attainable rate, and run a negative-cycle search on `-log(rate)`. Any cycle found is infinite money. Rerun it in CI whenever recipe data changes.
6. **Test the change against live wealth**, not against a new player only.

## Random rewards

- With a 1% drop, 37% of players have nothing after 100 tries, and 5% still have nothing after 298. Averages hide that group, and it is the one that writes reviews.
- Add a pity counter that guarantees or raises the chance, and publish the resulting *effective* rate. A guarantee at 100 raises an advertised 1% to about 1.58%.
- Simulate cost to complete a set, not cost of one item: duplicates dominate the last third.

## Pitfalls

- **Sinks that are a fixed amount.** A 100-gold repair is irrelevant at level 40. Scale with income or item value.
- **Percentage taxes that do not bite** because players trade directly. Check which channel really moves the value.
- **Fixing inflation by cutting faucets.** Newcomers are punished and veterans keep their hoard. Add desirable sinks at the top first.
- **Removing or revaluing currency already earned** destroys trust. Grandfather it or give notice and compensation.
- **Two currencies with an unofficial exchange rate**, through an item sold for one and bought with the other. The search above finds these if vendors are included.
- **Integer rounding.** Sell price of `floor(3 * 0.5)` against buying singly in bulk creates profitable rounding loops.
- **Duplicated items** look like inflation. Reconcile total created minus destroyed with total held, daily.

## Verify

- Median hours to each milestone in the simulation match the design within the stated tolerance for all three archetypes.
- After launch compare simulated and measured wealth percentiles by hours played; recalibrate where they part.
- The loop search returns nothing on current data, and catches an exploit that you plant on purpose.
- Watch real testers spend: if they never open the shop, the model of `wants` is wrong whatever the plots say.

## References

- [Value chains: balancing faucet-and-drain economies](https://lostgarden.com/2021/12/12/value-chains/)
- [What is game economy design (Machinations)](https://machinations.io/articles/what-is-game-economy-design)
