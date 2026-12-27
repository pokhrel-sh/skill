---
name: build-discrete-event-simulation
description: Build a discrete-event simulation with an event calendar, resources and process logic that matches theory before it is trusted. Use when modelling machines, hospitals, networks or job shops where state changes at instants, when SimPy resources leak or processes hang, when results change with event ordering, or when the last event at the horizon is missing. Not for sizing a service desk, see simulate-queues-and-service-systems.
license: MIT
metadata:
  subcategory: models
  technologies: python, simpy
  stage: implement
  level: mid
  environment: any
  tools: simpy
  outputs: event-driven model, conservation checks, trace log
  related: simulate-queues-and-service-systems, manage-random-streams-reproducibly, simulate-logistics-networks, verify-and-validate-simulations, model-state-machines-explicitly
  version: '1.0'
  provenance: original
---

# Build a discrete-event simulation

End state: a model whose entity count balances at every instant, whose simplest configuration reproduces a closed-form queue, and whose trace can be replayed from a seed.

## Workflow

1. **List what changes state, then keep only those as events.** Conveyor motion at constant speed is one arrival event, not a tick. If you find yourself scheduling "every 0.1 s", the model is a time-stepped one in disguise and will be slow and biased by the tick.
2. **Define the tie-break before writing logic.** Two events at the same time need a deterministic order: `(time, priority, sequence)`. SimPy already uses insertion order after priority, so adding an unrelated process can reorder simultaneous events. Where the order matters physically (departure before arrival at a full buffer), say so with an explicit priority.
3. **Hold resources inside `with` blocks.** A request that loses a race against a timeout stays in the queue, is granted later to nobody, and removes one unit of capacity for ever:

   ```python
   def customer(env, server, patience, service):
       with server.request() as req:      # exit cancels or releases, whichever applies
           result = yield req | env.timeout(patience)
           if req not in result:
               return "reneged"
           yield env.timeout(service)
           return "served"
   ```

4. **Handle interrupts by remaining work.** On a breakdown, catch `simpy.Interrupt`, subtract the elapsed time from the remaining service, and re-request. Restarting the full service time models a scrap-and-redo policy, which is a different machine.
5. **Record time-weighted statistics on change.** Accumulate `value * (now - last_change)`. Sampling queue length at arrival instants equals the time average only for Poisson arrivals.
6. **Reduce the model to a solvable case**, compare, then restore the detail.

## Pitfalls

- **`env.run(until=10)` stops before events scheduled at 10.** A shift-end or a final departure at exactly the horizon never runs. Run to a slightly later time, or run until a named event.
- **Breakdown clocks on the wrong basis.** Mean time between failures quoted in operating hours must not advance while the machine is idle or starved; using calendar time overstates failures on lightly loaded stations.
- **Deadlock looks like a quiet finish.** When every process waits on another, the calendar empties and `env.run()` returns normally. At the end, assert that nothing is still in the system or that the horizon was reached.
- **Blocking after service.** A machine with a full downstream buffer still occupies its unit. Releasing the machine first and then waiting for buffer space invents capacity.
- **Floating-point times that should coincide** differ in the last bits, so ties resolve arbitrarily. Use integer ticks (milliseconds, say) if simultaneity is meaningful.

## Verify

- Conservation at every event: `created == in_system + completed + reneged + scrapped`. Assert it inside the run, not at the end only.
- M/M/1 with arrival rate 0.9 and service rate 1 must give a mean wait in queue of 9.0 and mean number in system of 9.0. Allow long runs: 500 customers from an empty start average about 7.4.
- Little's law `L = λW` computed from independently collected `L` and `W`. A mismatch is a bookkeeping bug, whatever the distributions.
- After the last customer leaves, each resource has zero users and an empty queue.
- Two runs with the same seed give byte-identical event traces.

## References

- [SimPy shared resources guide](https://simpy.readthedocs.io/en/latest/topical_guides/resources.html)
- [SimPy environments and `until` semantics](https://simpy.readthedocs.io/en/latest/topical_guides/environments.html)
