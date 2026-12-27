---
name: build-cellular-automata
description: Implement cellular automata and lattice models with correct synchronous updates, neighbourhoods and boundaries, and prove them against known patterns and flow relations. Use when a Game of Life glider falls apart, when a forest fire, traffic or lattice-gas model shows checkerboards or diagonal bias, or when a grid update must be vectorised without changing results. Not for mobile decision-making agents, see build-agent-based-models.
license: MIT
metadata:
  subcategory: models
  technologies: python, numpy
  stage: implement
  level: junior
  environment: any
  tools: numpy
  outputs: vectorised update rule, boundary handling, pattern and conservation tests
  related: build-agent-based-models, simulate-road-traffic, write-portable-simd-code, manage-random-streams-reproducibly
  version: '1.0'
  provenance: original
---

# Build cellular automata

End state: an update that reads only the previous generation, a deliberate boundary, and agreement with a known pattern or an exact flow formula.

## Workflow

1. **Fix four choices in writing**: state set, neighbourhood (4-cell von Neumann or 8-cell Moore), boundary (periodic, fixed, reflecting) and update scheme. Published thresholds depend on all four.
2. **Double-buffer.** Compute the next grid from the current one, then swap. In-place updates turn a synchronous rule into a raster-order sweep, where a cell sees two neighbours from the future and the rest from the past. That is why gliders disintegrate.
3. **Vectorise with shifts**, and keep a slow, obvious loop as the test oracle:

   ```python
   import numpy as np

   def life(g):
       n = sum(np.roll(g, (i, j), (0, 1))
               for i in (-1, 0, 1) for j in (-1, 0, 1) if (i, j) != (0, 0))
       return ((n == 3) | ((g == 1) & (n == 2))).astype(np.uint8)
   ```

   `np.roll` is periodic. For dead walls, pad with a border of zeros and slice it off. Cast boolean grids first: `a + b` on two boolean arrays is a logical OR, so a count written that way is only ever 0 or 1.
4. **For moving particles, use a rule that conserves by construction.** Either split into blocks that alternate offset each step (Margolus neighbourhood), or compute a move mask once and apply it to both the source and destination cells.
5. **For stochastic rules, draw one random number per cell per step** from the grid shape, not per occupied cell. The stream then stays aligned when occupancy changes, and two scenarios can be compared cell by cell.
6. **Resolve conflicts explicitly** when two particles want one cell: choose the winner at random. "Last write wins" both destroys a particle and biases direction.

## Pitfalls

- **Checkerboards from synchrony.** With parallel updates, two sublattices may evolve independently, giving a flicker with period two that random-sequential updating removes. If a pattern exists under one scheme only, report it as a property of the scheme.
- **Diagonal speed.** A Moore front moves one cell diagonally per step, which is 1.41 times the axial distance, so spreading shapes are square. Weighting diagonals by distance or using a hexagonal grid reduces the anisotropy.
- **`uint8` counts wrap** with large-radius neighbourhoods or weighted sums above 255. Choose the accumulator type from the maximum possible sum.
- **Wrap-around contamination.** Growing patterns re-enter on a torus. Stop when the active region touches the edge, or enlarge the grid.

## Verify

- **Glider**: after 4 generations the pattern equals itself shifted by one cell diagonally. On an `L x L` torus it returns to its start after `4L` steps.
- **Rule 184 traffic** started from a random row on a ring settles to flow `min(d, 1 - d)` at density `d`, and the car count never changes.
- **Single-speed Nagel-Schreckenberg traffic** with slowdown probability `p` has the exact parallel-update flow `(1 - sqrt(1 - 4 * (1 - p) * d * (1 - d))) / 2`. For `p = 0.25`, `d = 0.5` that is 0.25; a 2,000-cell ring reproduces it to three digits.
- **Fire spread that always ignites neighbours** is site percolation: on a square lattice it crosses large grids above tree density 0.593 with 4 neighbours and above 0.407 with 8. A different threshold means the neighbourhood is wrong.
- The vectorised step equals the loop version on random grids, including non-square ones, which catch swapped axes.

## References

- [Chowdhury, Santen and Schadschneider, Statistical physics of vehicular traffic](https://arxiv.org/abs/cond-mat/0007053)
- [NumPy roll](https://numpy.org/doc/stable/reference/generated/numpy.roll.html)
