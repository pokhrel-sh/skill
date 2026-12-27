---
name: simulate-logistics-networks
description: Simulate multi-echelon inventory, warehouses and transport so service levels, stock and cost trade off credibly. Use when fill rate in the model beats reality, safety stock formulas miss the target, orders amplify upstream, lost sales and backorders are confused, or a new depot, reorder policy or lead time must be evaluated. Not for optimising vehicle tours, see solve-vehicle-routing-problems.
license: MIT
metadata:
  subcategory: applied
  technologies: python, simpy
  stage: design
  level: senior
  environment: any
  tools: simpy
  outputs: network model, policy comparison, service and cost curves
  related: build-discrete-event-simulation, solve-vehicle-routing-problems, optimize-warehouse-picking, simulate-queues-and-service-systems, reduce-monte-carlo-variance
  version: '1.0'
  provenance: original
---

# Simulate logistics networks

End state: an inventory and flow model that reproduces a known single-site result exactly, then current operations, and only then answers what-if questions.

## Workflow

1. **Define service before modelling.** Three measures are often mixed up:

   | Measure | Definition |
   |---|---|
   | Cycle service level | Share of replenishment cycles with no stockout |
   | Fill rate | Share of demanded units met from the shelf |
   | On time in full | Share of orders delivered complete by the promised date |

   One policy can score 80% on the first and 97% on the second.
2. **Settle unmet demand: backorder or lost.** With lost sales the inventory position differs, orders shrink, and formulas derived for backorders overstate the stock needed. Decide partial shipments too.
3. **Order on inventory position** (on hand plus on order minus backorders), never on hand alone. Using on-hand stock reorders every review until the first delivery lands.
4. **Rebuild demand from requests, not sales.** Sales during stockouts are censored at the stock available, so fitting to them builds the shortage into the model.
5. **Sample lead times from history with their correlation to load.** Port congestion hits all orders at once. Independent draws average the risk away, and also let later orders overtake earlier ones, which few carriers do.
6. **Schedule events in a fixed daily order**: receive, serve backorders, serve new demand, review, order. Swapping receipt and demand shifts the effective lead time by a day and moves the fill rate noticeably.
7. **Compare policies on the same demand and lead-time streams**, after a warm-up of several cycles of the *slowest* item.

## Pitfalls

- **Safety stock from demand variance only.** With variable lead time the standard deviation over the lead time is `sqrt(L * sd_d² + d² * sd_L²)`. For steady fast movers the second term usually dominates. Periodic review adds the review period to `L`.
- **Normal demand for slow movers** generates negative and fractional units. Use Poisson, negative binomial or empirical draws when mean lead-time demand is under about 10.
- **Bullwhip created by the policy.** Recomputing order-up-to levels from a short moving average amplifies orders even under stable demand. Look for it in your model before blaming customers.
- **Infinite upstream supply.** Assuming the supplier always ships makes every downstream result optimistic, and hides the value of central stock.
- **Truck capacity as a continuous rate.** Consolidation waits and full-load rules set real transport cost. Model departures as events.
- **Average cost at a single service point.** Plot cost against fill rate for each policy; curves cross.

## Verify

- **Base stock with Poisson demand**: units on order follow a Poisson distribution with mean demand rate times mean lead time, whatever the lead-time distribution (Palm's theorem, independent lead times, backorders). For base stock 8 and mean 6, the fill rate is `P(X <= 7) = 0.744`; a 300,000-order run with lead times of 1 or 5 gives the same to two digits.
- **Constant demand**, order quantity `Q`: average cycle stock is `Q/2`, and the cost minimum lies at `sqrt(2*K*D/h)`.
- **Order-up-to with a `p`-period moving average** and total lead time `L` under independent demand: order variance over demand variance equals `1 + 2L/p + 2L²/p²`.
- **Unit balance** at each site and in transit: initial plus received minus shipped equals on hand. Check every simulated day.
- **Little's law for goods**: pipeline stock equals throughput times transit time.
- Replaying last year with actual orders reproduces monthly stock and fill rate before any scenario is discussed.

## References

- [Stockpyl, inventory models and simulation](https://stockpyl.readthedocs.io/en/latest/)
- [King, Understanding safety stock and mastering its equations](https://web.mit.edu/2.810/www/files/readings/King_SafetyStock.pdf)
