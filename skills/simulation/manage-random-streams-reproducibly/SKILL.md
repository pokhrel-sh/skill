---
name: manage-random-streams-reproducibly
description: Give every worker, replication and model component its own statistically independent random stream that can be recreated. Use when parallel workers return identical random numbers, results change with thread or process count, seed plus rank is used for seeding, adding one random draw changes an unrelated part, or a checkpoint restart diverges. Not for making unit tests deterministic, see test-time-and-randomness-deterministically.
license: MIT
metadata:
  subcategory: rigor
  technologies: python, numpy, c++, jax
  stage: implement
  level: mid
  environment: any
  tools: numpy
  outputs: seeding scheme, stream-per-component layout, restart and independence tests
  related: reduce-monte-carlo-variance, make-scientific-code-reproducible, build-monte-carlo-simulations, test-time-and-randomness-deterministically, structure-jax-training-code
  version: '1.0'
  provenance: original
---

# Manage random streams reproducibly

End state: one recorded root seed regenerates any single replication, on any number of workers, and changing one component leaves the others' draws alone.

## Workflow

1. **Remove global state.** Replace `np.random.normal(...)` with a `Generator` passed as an argument. Code that calls a hidden global generator cannot be parallelised safely.
2. **Derive streams by identity, not by order of creation:**

   ```python
   import numpy as np

   ROOT = 20240517
   COMPONENTS = {"arrivals": 0, "service": 1, "failures": 2}

   def stream(replication, component):
       key = (replication, COMPONENTS[component])
       return np.random.default_rng(np.random.SeedSequence(ROOT, spawn_key=key))

   rng = stream(replication=17, component="service")
   ```

   Replication 17 can now be rerun alone. Never use Python's `hash()` of a string for the key: it is randomised per process.
3. **Seed by work item, never by worker.** Streams tied to rank or thread id change the answer whenever the job runs on a different number of cores.
4. **Use counter-based generators where work is dynamic** (GPU, particle codes). Philox or Threefry turn `(seed, step, particle)` straight into a random number, with no state to store or synchronise. In JAX the same idea is `jax.random.fold_in(key, step)`.
5. **Save generator state in checkpoints**: `rng.bit_generator.state` is a plain dictionary.
6. **Record** root seed, bit-generator name, library version and stream layout with every result.

## Pitfalls

- **`seed + rank` collides across experiments.** Seed 1 rank 2 and seed 2 rank 1 are the same stream, so "independent" repeats share data. Hash both, as in `default_rng([rank, seed])`, or use spawn keys.
- **Forked workers inherit NumPy's global state.** Each child then produces the same sequence. Python's own `random` module is reseeded after a fork, which makes the bug look inconsistent.
- **`SeedSequence.spawn` is stateful.** Calling `spawn(1)` twice gives children 0 and 1. A retry loop that spawns again receives a different stream; explicit `spawn_key` does not have that problem.
- **`Generator` streams may change between NumPy releases** by policy, when a better algorithm lands. Only the legacy `RandomState` is frozen. Pin the version, or store the draws, when bit-exact output matters.
- **`std::normal_distribution` is not portable.** The C++ standard fixes the output of `std::mt19937`, but not of the distributions, so libstdc++, libc++ and MSVC differ. Ship your own transform if results must match.
- **Seeding `mt19937` from one 32-bit integer** reaches a tiny part of its state space, and among a few tens of thousands of random 32-bit seeds a repeat is likely (birthday bound near 77,000 for even odds).
- **Rejection methods consume a variable number of draws**, so two scenarios lose alignment. Give each entity its own stream, or use inverse transforms, for paired comparisons.

## Verify

- Run the same job on 1, 2 and 7 workers, sort by work item, and compare exactly.
- Checkpoint at the midpoint, restart, and compare the final state with an uninterrupted run.
- Add an unused draw in one component. Other components' outputs are unchanged.
- **Independence across streams**: average the first draw of 10,000 streams. For uniforms the mean should lie within `0.5 ± 0.0058` (two standard errors), and the correlation between neighbouring streams within ±0.02.
- **Variance test**: the variance of replication means, times the replication length, agrees with the within-run variance for independent draws. Shared streams show up as a far smaller or zero spread.

## References

- [NumPy parallel random number generation](https://numpy.org/doc/stable/reference/random/parallel.html)
- [NEP 19, NumPy's stream compatibility policy](https://numpy.org/neps/nep-0019-rng-policy.html)
- [Random123 counter-based generators](https://github.com/DEShawResearch/random123)
- [jax.random](https://docs.jax.dev/en/latest/jax.random.html)
