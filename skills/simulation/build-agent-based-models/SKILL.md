---
name: build-agent-based-models
description: Build agent-based models whose emergent behaviour comes from the rules rather than from update order, grid artefacts or a single lucky seed. Use when results differ between runs or after refactoring the agent loop, when agents with low ids always win, when migrating Mesa schedulers to AgentSet, or when a reviewer asks how the model was tested. Not for aggregate stocks and flows, see build-system-dynamics-models.
license: MIT
metadata:
  subcategory: models
  technologies: python, mesa, netlogo
  stage: implement
  level: senior
  environment: any
  tools: mesa
  outputs: agent model, ODD description, replication summary
  related: build-cellular-automata, simulate-epidemics, manage-random-streams-reproducibly, run-global-sensitivity-analysis, build-city-and-management-simulations
  version: '1.0'
  provenance: original
---

# Build agent-based models

End state: a model documented well enough to reimplement, that matches a mean-field or martingale result in its simplest setting, and whose claims rest on distributions over seeds.

## Workflow

1. **Write the schedule as an explicit decision.** Three common choices give different science:

   | Activation | Meaning | Use when |
   |---|---|---|
   | Synchronous (stage then commit) | All see the old state | There is a real global clock, or cells are symmetric |
   | Random sequential, reshuffled each step | One full sweep, no fixed advantage | Default for social and economic models |
   | Event-driven with exponential waits | Continuous time | Rates are known in physical units |

2. **Write the ODD description now** (overview, design concepts, details). The "process overview and scheduling" section is where most irreproducible models fail.
3. **Separate perception from action.** Compute decisions from a snapshot, then apply them. If an agent reads neighbours already updated in this sweep, information crosses the whole population in one step.
4. **Pass one model-owned generator** to every random choice, including iteration order.
5. **Pick the replicate count from the output's variance.** Plot the coefficient of variation of the metric against the number of runs and stop where it flattens. Report quantiles; ABM outputs are often bimodal, and the mean then describes a run that never happens.
6. **Sweep parameters only after step 5**, varying population size too: a phenomenon that disappears from 500 to 5,000 agents is finite-size noise.

## Mesa specifics

- Mesa 3 removed `mesa.time` schedulers. `RandomActivation` becomes `self.agents.shuffle_do("step")`; `self.agents.do("step")` keeps insertion order, which is exactly the low-id bias.
- `unique_id` is assigned by `Agent.__init__(model)`; do not pass it.
- In Mesa 3 an integer `rng=` seeds the model; `seed=` is removed in Mesa 4, which was still a pre-release when this was written.
- **Mesa 4 copies the generator passed to `Model(rng=...)`.** A loop that builds ten models from one generator gives ten *identical* replications with no warning. Use `for child in rng.spawn(10)`.

## Pitfalls

- **Set iteration.** Looping over a Python `set` of strings or objects changes order between processes, so a fixed seed does not reproduce the run.
- **Agents removed during the sweep** still act if the loop iterates over a copied list. Check aliveness at activation.
- **Torus or walls chosen by default.** Clustering near walls is often just fewer neighbours. Rerun with the other boundary before interpreting spatial patterns.
- **Tuning rules until the picture looks right** and then presenting the picture as evidence. Reserve a pattern that was not used in tuning.

## Verify

- **Neutral voter model**: agents on a regular graph copy a random neighbour. The probability of consensus on opinion A equals its initial fraction. Over many seeds starting at 30%, about 30% must end at A; bias exposes an ordering bug.
- **Mean-field limit**: replace spatial contact with uniform mixing. An SIR rule with R0 = 2 must infect about 79.7% of a large population in runs that take off.
- **Random walk**: unit steps in two dimensions give mean squared displacement equal to the number of steps.
- Conserved quantities, such as total money in an exchange model, are exactly constant when held as integers.
- Shuffle the agent creation order. The output distribution must not move.

## References

- [ODD protocol, second update](https://www.jasss.org/23/2/7.html)
- [Mesa migration guide](https://mesa.readthedocs.io/latest/migration_guide.html)
