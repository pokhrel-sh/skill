---
name: simulate-road-traffic
description: Build and calibrate microscopic traffic simulations in SUMO or similar tools without being fooled by teleports, blocked insertions or unfinished trips. Use when delay looks too low in a congested network, vehicles vanish or teleport, demand never enters, results differ by seed, or a signal plan must be compared fairly. Not for finding routes on a map, see build-routing-with-osrm-or-valhalla.
license: MIT
metadata:
  subcategory: applied
  technologies: sumo, python
  stage: test
  level: mid
  environment: any
  tools: sumo
  outputs: network and demand files, calibration table, scenario comparison with confidence intervals
  related: build-cellular-automata, calibrate-simulation-parameters, build-routing-with-osrm-or-valhalla, manage-random-streams-reproducibly, build-transit-routing-from-gtfs
  version: '1.0'
  provenance: original
---

# Simulate road traffic

End state: a network that reproduces observed counts and travel times, metrics that include the vehicles which never got in or out, and scenario differences tested over seeds.

## Workflow

1. **Repair the network before demand.** Imported map data gets lane counts, turn connections and signal programs wrong. Inspect every signalised junction in the editor; one missing turn lane outweighs any driver parameter.
2. **Build demand from counts**, not random trips. SUMO's `routeSampler.py` selects routes to match edge or turn counts.
3. **Run with accounting switched on:**

   ```bash
   sumo -n net.net.xml -r routes.rou.xml --end 7200 --seed 1 \
     --statistic-output stats.xml --duration-log.statistics \
     --tripinfo-output trips.xml \
     --tripinfo-output.write-unfinished --tripinfo-output.write-undeparted
   ```

4. **Read the counts before the delay.** In `stats.xml` check `loaded`, `inserted`, `running`, `waiting` and `teleports`. Averages cover finished trips only by default. In one deliberately overloaded 4 by 4 grid, 3,600 vehicles were loaded, 2,595 never entered, 63 teleports were recorded, and the reported mean departure delay of 1.07 s described just the 99 that finished.
5. **Calibrate in order:** saturation flow at stop lines (headway and gap parameters), then free-flow speeds, then route choice, then network-wide counts. Reversing it makes demand compensate for wrong capacity.
6. **Compare plans with common seeds**, at least 10, and give the interval for the paired difference in total time including departure delay.

## Defaults that surprise

| Setting | Default | Consequence |
|---|---|---|
| `--time-to-teleport` | 300 s | A stuck vehicle is moved ahead, dissolving gridlock |
| `--max-depart-delay` | -1 (never dropped) | Queues form off the network, invisibly |
| `--collision.action` | `teleport` | Collisions become teleports with a warning |
| `--seed` | 23423, fixed | Repeated runs are identical, not evidence of stability |
| `--step-length` | 1 s | Coarse for signals and close following; action points follow it |

## Pitfalls

- **Disabling teleports to look rigorous** (`--time-to-teleport -1`) locks the grid for ever from a single bad connection. Fix the reason printed in the warning (`wrong lane`, `yield`, `jam`), then keep teleports as an alarm with a threshold near zero.
- **One-pass shortest routes overload one corridor.** Drivers in reality spread out. Iterate to equilibrium with `duaIterate.py` or enable periodic rerouting, and say which.
- **Averaging trip time over completed trips** rewards a plan that strands traffic. Compare total time in system for the same demand and run until the network empties.
- **Warm-up.** An empty network has no queues. Load it for at least the longest trip time before measuring.
- **Smaller time steps change capacity** as well as smoothness, so recalibrate after changing `--step-length`.

## Verify

- **Single-lane capacity**: with the Krauss model at `sigma=0`, the equilibrium flow is `1 / (tau + (length + minGap) / v)`. For `tau` 1 s, 5 m cars, 2.5 m gap and 13.89 m/s that is about 2,340 vehicles per hour. Measure it with an induction loop on a ring.
- **Shock speed**: when a queue forms, its tail travels at `(q2 - q1) / (k2 - k1)` between the two traffic states.
- **Isolated signal below saturation**: uniform delay is `C*(1 - g/C)² / (2*(1 - v/s))` for cycle `C`, green `g`, arrival flow `v` and saturation flow `s`.
- **Vehicle balance**: loaded equals waiting plus running plus arrived.
- **Counts**: hourly GEH statistic `sqrt(2*(m-c)²/(m+c))` below 5 on at least 85% of links is the customary acceptance test. Validate on travel times that were not used in calibration.

## References

- [SUMO: why vehicles are teleporting](https://github.com/eclipse-sumo/sumo/blob/main/docs/web/docs/Simulation/Why_Vehicles_are_teleporting.md)
- [SUMO: randomness](https://github.com/eclipse-sumo/sumo/blob/main/docs/web/docs/Simulation/Randomness.md)
- [Treiber, Hennecke and Helbing, Congested traffic states](https://arxiv.org/abs/cond-mat/0002177)
