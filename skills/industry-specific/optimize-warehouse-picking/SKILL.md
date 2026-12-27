---
name: optimize-warehouse-picking
description: Cut picker travel and errors in a warehouse through slotting, order batching, routing and scan verification, measured on real order history. Use when pick rates stall, walkers criss-cross aisles, batches jam at packing, or someone wants an algorithm for pick paths. Not for road vehicle routes; see solve-vehicle-routing-problems. Not for stock accuracy at checkout; see prevent-inventory-overselling.
license: MIT
metadata:
  subcategory: logistics
  technologies: python, or-tools
  stage: optimize
  level: senior
  environment: warehouse management system
  tools: simulation, or-tools
  outputs: travel baseline, slotting plan, batching and routing logic, pilot result
  related: solve-vehicle-routing-problems, prevent-inventory-overselling, build-dispatch-and-eta-systems, model-capacity-with-queueing-theory, design-idempotent-batch-pipelines
  version: '1.0'
  provenance: original
---

# Optimize warehouse picking

End state: a pilot zone shows more lines per labour hour than a matched control, with mis-picks and packing delay no worse.

## Workflow

1. **Split a pick tour into time buckets** by watching or timestamping scans: setup, travel, search, pick, congestion, drop-off. Travel is usually the largest share in manual picking, but confirm it. If search dominates, fix labels and bin layout before writing any optimiser.
2. **Build a walkable distance matrix** from the aisle graph, including one-way aisles, cross-aisles and gates. Straight-line distance between bins on opposite sides of a rack is nearly zero and entirely wrong.
3. **Replay 4 to 8 weeks of order lines** through a simulator with today's policy. Calibrate until simulated tour lengths agree with observed ones. Every later claim depends on that baseline.
4. **Fix slotting first.** Place fast movers near the depot at waist height, and put items often ordered together nearby. A few hundred moves can capture much of the gain; rank candidate moves by saved travel per move.
5. **Batch orders** that share aisles, within cart capacity and dispatch cutoff. A seed-and-add heuristic is enough to begin: choose the most urgent order, then add the order with the smallest extra travel.
6. **Route each batch**, then pilot in one zone for at least two weeks.

## Decisions

| Situation | Route policy |
|---|---|
| High pick density per aisle | S-shape: traverse each visited aisle fully |
| One or two picks per aisle | Return or largest-gap |
| Single block, need the optimum | Dynamic programming over aisles (Ratliff and Rosenthal), which is fast |
| Many cross-aisles or obstacles | Small travelling-salesman solve on the graph distances |

- **Discrete, batch, zone or wave:** batch when orders are small and overlap. Zone when the building is large and consolidation capacity exists. Keep waves only if truck departures demand them; continuous release avoids the idle tail at each wave's end.

## Pitfalls

- **The optimal path that nobody follows.** Pickers abandon routes that look odd or reverse direction. A slightly longer, consistent rule often performs better on the floor.
- Bigger batches lower travel but raise sorting effort and errors. Total time per line has a minimum; find it, do not maximise batch size.
- Putting all fast movers in one aisle creates a queue. Spread them over a few nearby aisles and model congestion.
- Short picks break routing: the system says 5, the bin has 2. Trigger replenishment and a recount of that bin on the spot, and reassign the remainder.
- Improving pick rate while packing is the bottleneck only builds a pile of totes.
- Individual pick-rate targets can raise injury risk, and in some places regulated. California, for example, has a warehouse quota law (Labor Code 2100 onward). Involve operations and legal before surfacing personal scores.

## Verify

- Simulated distance per line under the new policy, against the calibrated baseline on orders not used for tuning.
- Pilot versus control in the same weeks: lines per labour hour, mis-pick rate, orders missing cutoff, time in packing queue.
- Require a bin scan and an item scan per pick; report the rate of overridden scans.
- Re-run slotting analysis monthly, because seasonal demand undoes it.

## References

- [De Koster, Le-Duc and Roodbergen, order picking review](https://doi.org/10.1016/j.ejor.2006.07.009)
- [OR-Tools routing](https://developers.google.com/optimization/routing/tsp)
