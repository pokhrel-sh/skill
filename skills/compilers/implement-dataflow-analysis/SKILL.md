---
name: implement-dataflow-analysis
description: Implement forward and backward dataflow analyses such as liveness, reaching definitions, definite assignment and constant propagation with a sound lattice and fast worklist. Use when an analysis loops forever, is wrong only for loops, reports false "possibly uninitialised" errors, or is slow on big functions. Not for the transformations that use it; see implement-core-optimization-passes.
license: MIT
metadata:
  subcategory: middle
  technologies: any, python
  stage: implement
  level: senior
  environment: any
  tools: none
  outputs: analysis framework, lattice definitions, loop test cases
  related: design-ssa-intermediate-representation, implement-core-optimization-passes, implement-register-allocation, write-static-analysis-rules, define-formal-semantics
  version: '1.0'
  provenance: original
---

# Implement dataflow analysis

End state: a small generic solver, and analyses that are each defined by a lattice, a direction, a boundary value and a transfer function, all proven to terminate.

## Workflow

1. **Classify the question** before coding:

   | Analysis | Direction | Join | Start value inside |
   |---|---|---|---|
   | Liveness | Backward | Union | Empty |
   | Reaching definitions | Forward | Union | Empty |
   | Definite assignment, available expressions | Forward | Intersection | *Everything* |
   | Very busy expressions | Backward | Intersection | *Everything* |

2. **Separate the boundary value from the start value.** The entry block gets the boundary (nothing is assigned); every other block starts at the optimistic top. Starting a "must" analysis at empty stays sound but gives useless answers in loops, because the back edge contributes "nothing" forever.
3. **Use one solver**:

   ```python
   def solve(order, preds, succs, boundary, top, meet, transfer):
       """Forward analysis. order: reverse postorder; order[0] is the entry."""
       rank = {b: i for i, b in enumerate(order)}
       out = {b: top for b in order}
       into, work = {}, set(order)
       while work:
           b = min(work, key=rank.__getitem__)
           work.remove(b)
           value = boundary if b == order[0] else top
           for p in preds[b]:
               if p in out:
                   value = meet(value, out[p])
           into[b] = value
           new = transfer(b, value)
           if new != out[b]:
               out[b] = new
               work.update(s for s in succs[b] if s in rank)
       return into, out
   ```

   For backward problems pass postorder and swap the two edge maps. Use a priority queue or a bit set over ranks in production.
4. **Prove termination**: the transfer function must be monotone and the lattice must have finite height. Intervals do not; add widening at loop headers, followed by one or two narrowing passes.
5. **Store results per block only**, and recompute inside a block by stepping through the instructions.
6. **Turn a reported fact into an explanation.** For user-facing messages, search backwards for a path that shows the problem.

## Decisions

- **Dense or sparse.** Facts about single values in SSA form (constants, ranges, nullness) propagate along def-use edges and touch each value a few times. Facts about memory or program points need the dense form.
- **Combine constant propagation with reachability.** Sparse conditional constant propagation assumes that branches are not taken until proven. Running the two separately, in any order and any number of times, finds less.
- **Bit vectors** suit up to some thousands of facts. For liveness over many values, computing per value by walking back from its uses uses less memory.

## Pitfalls

- **Phi inputs are used on the edge**, not in the block of the phi. Making them live-in at the top of the block causes every input to interfere with the others.
- **Exceptions leave from the middle of a block.** Definite assignment at a handler must join the state before each instruction that can throw.
- **A non-monotone transfer** usually shows as oscillation between two states. Assert in debug builds that each update moves in a single direction.
- **Unreachable predecessors** poison a union with junk, or leave an intersection at "everything". Iterate over reachable blocks only.
- **Aliasing.** A store through a pointer invalidates every fact about variables whose address was taken. Exclude these at the start.
- **Unsound for users, sound for optimisers.** A lint may drop doubtful cases; an optimiser may never. Do not share one implementation with a tolerance flag.

## Verify

- Hand-solve five graphs: straight line, diamond, loop, nested loops, and a loop with two entries. Check the solver against each.
- Shuffle the initial worklist order. The result must be identical, only the number of steps changes.
- Compare with ground truth: instrument an interpreter, run random programs, and confirm that no observed fact contradicts the analysis.
- Count block visits. With reverse postorder, bit-vector problems on reducible graphs settle in about the loop nesting depth plus two rounds.

## References

- [Cornell CS 6120: data flow](https://www.cs.cornell.edu/courses/cs6120/2020fa/lesson/4/)
- [rustc MIR dataflow framework](https://rustc-dev-guide.rust-lang.org/mir/dataflow.html)
- [Clang: data flow analysis introduction](https://clang.llvm.org/docs/DataFlowAnalysisIntro.html)
