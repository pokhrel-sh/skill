---
name: solve-vehicle-routing-problems
description: Model and solve delivery and field-service routing with capacities, time windows, breaks and optional stops using OR-Tools, PyVRP or VROOM. Use when RoutingModel returns no solution, a solver never ends, routes ignore time windows, or dispatchers reject the "optimal" plan. Not for computing travel times; see build-routing-with-osrm-or-valhalla.
license: MIT
metadata:
  subcategory: routing
  technologies: or-tools, pyvrp, vroom, python
  stage: implement
  level: senior
  environment: any
  tools: ortools, pyvrp, vroom
  outputs: constraint model, solver configuration, benchmark against current plans
  related: build-routing-with-osrm-or-valhalla, choose-optimization-algorithms, build-transit-routing-from-gtfs, design-trustworthy-benchmarks
  version: '1.0'
  provenance: original
---

# Solve vehicle routing problems

End state: every instance returns a plan, infeasible stops are listed with a reason, and the plan beats current practice on a cost the business agreed to.

## Decisions

| Situation | Solver |
|---|---|
| Unusual side constraints, breaks, resources, custom dimensions | OR-Tools routing |
| Classic capacity, time window, multi-depot, pickup and delivery; quality first | PyVRP |
| Low-latency JSON service on top of OSRM or Valhalla | VROOM |
| Under about 15 stops for one vehicle, exact answer wanted | CP-SAT with a circuit constraint |

## Workflow

1. **Agree on the objective** before coding: vehicles used, driver hours, distance, lateness. Give relative costs in money, since weights without units are never settled.
2. **Get a real duration matrix**, add service time per stop, and handle unreachable pairs before the solver sees them.
3. **Scale to integers.** OR-Tools needs integer arc costs; use seconds and metres. A float callback fails as an unhelpful `SystemError`.
4. **Make stops optional with a penalty** so that no single impossible stop loses the entire plan:

   ```python
   for node in range(1, n_nodes):
       routing.AddDisjunction([manager.NodeToIndex(node)], drop_penalty[node])

   params = pywrapcp.DefaultRoutingSearchParameters()
   params.first_solution_strategy = (
       routing_enums_pb2.FirstSolutionStrategy.PARALLEL_CHEAPEST_INSERTION)
   params.local_search_metaheuristic = (
       routing_enums_pb2.LocalSearchMetaheuristic.GUIDED_LOCAL_SEARCH)
   params.time_limit.FromSeconds(30)
   solution = routing.SolveWithParameters(params)
   if solution is None:
       raise RuntimeError(f"routing status {routing.status()}")
   ```

5. **Add constraints one at a time**, solving after each. The constraint that turns the answer into `None` is then known.
6. **Compare with history.** Replay past days with the information that was available that morning.

## Pitfalls

- **Without a metaheuristic and a time limit, OR-Tools stops at the first local optimum** and returns in milliseconds. With guided local search and no limit it never stops.
- **Drop penalties must exceed the cost of serving.** If they are too low, the solver correctly skips distant customers. Use tiers for priorities.
- **Node numbers are not indices.** Multiple vehicles duplicate depots internally; always convert with `NodeToIndex` and `IndexToNode`, and use `routing.Start(v)` for vehicle time windows.
- **Zero waiting slack** makes early arrival infeasible. The second argument of `AddDimension` is the maximum wait, and beginners often leave it at 0.
- **`fix_start_cumul_to_zero=True` on the time dimension** forces all vans to depart at time 0 and conflicts with shift starts.
- **Pickup and delivery needs three statements**: the pair, the same vehicle, and pickup time not after delivery time.
- **Straight-line distances ruin plans across rivers.** Results look compact on the map and fail on the road.
- **Tiny input changes reshuffle everything.** For re-planning during the day, fix the started stops and charge for moving the rest.

## Verify

- Check each returned plan with independent code that recomputes load, arrival times and breaks from the raw input.
- Give the solver a two-stop problem with a known answer, and an infeasible one that must list the dropped stop.
- Run a fixed instance at 5, 30 and 300 s. If cost still falls by more than about 1% at the end, the limit is too short.
- Have dispatchers mark unacceptable routes on ten real days, and record each objection as a constraint or cost.

## References

- [OR-Tools: vehicle routing](https://developers.google.com/optimization/routing)
- [OR-Tools: routing options](https://developers.google.com/optimization/routing/routing_options)
- [PyVRP documentation](https://pyvrp.org/)
- [VROOM API](https://github.com/VROOM-Project/vroom/blob/master/docs/API.md)
