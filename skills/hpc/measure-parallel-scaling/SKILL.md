---
name: measure-parallel-scaling
description: Run and interpret strong and weak scaling studies that hold up in a paper or an allocation proposal. Use when asked for a scaling plot, when speedup looks superlinear or collapses at some node count, when choosing how many nodes a job should use, or when a reviewer questions the baseline. Not for single-kernel timing; see benchmark-numerical-kernels-rigorously.
license: MIT
metadata:
  subcategory: measurement
  technologies: mpi, openmp, slurm
  stage: test
  level: mid
  environment: linux cluster
  tools: srun, sacct
  outputs: scaling tables, efficiency plot, serial fraction estimate, recommended node count
  related: benchmark-numerical-kernels-rigorously, parallelize-loops-with-openmp, overlap-mpi-communication, write-slurm-job-scripts, analyze-memory-bandwidth-limits
  version: '1.0'
  provenance: original
---

# Measure parallel scaling

End state: tables another person can regenerate, a named cause for the loss of efficiency, and a node count chosen by a rule.

## Decide what the study is for

- *Strong scaling* (fixed total size): how fast can this one problem get? It justifies a node count.
- *Weak scaling* (fixed size per rank): can we solve larger problems? It justifies a machine.

An allocation request normally needs strong scaling of the actual production case, not of a benchmark.

## Workflow

1. **Fix the unit.** Within a node, scale over cores to understand memory limits. Across nodes, use **one full node as the baseline**. Starting from a single core makes the multi-node curve look bad for reasons that have nothing to do with communication.
2. **Pick an honest baseline.** For absolute speedup, use the best serial or single-node version, not the parallel code with one rank. If the problem does not fit on one node, start at the smallest count that fits and say so.
3. **Time the solver loop, not the whole job.** Exclude start-up and I/O, and report them on their own, since a real run repeats them differently. Take the *maximum* over ranks after a barrier.
4. **Run at 1, 2, 4, 8 ... nodes**, at least three times each, in separate jobs on different days if you can. Fix pinning, frequency policy and the modules. Record the node list.
5. **For weak scaling, grow the work, not only the grid.** If the iteration count rises with size, report time per iteration as well as time to solution. With an explicit scheme, the time step shrinks along with the cell size, so fix the number of steps.
6. **Break the time into compute, communication wait and imbalance**, at each scale.

## Formulas

| Quantity | Strong | Weak |
|---|---|---|
| Speedup | S(n) = T(1) / T(n) | Scaled: n × T(1) / T(n) |
| Efficiency | S(n) / n | T(1) / T(n) |

The Karp-Flatt estimate, `e = (1/S - 1/n) / (1 - 1/n)`, tells the causes apart. If `e` is constant as n grows, a serial part limits you. If it rises, overhead such as communication or imbalance is growing, and removing serial code will not help.

## Choosing the node count

Use the largest n with efficiency above a stated threshold (70% is common, and many centres publish their own). Plot node-hours per result beside time to result. Beyond that point, run several independent jobs instead.

## Pitfalls

- **Superlinear speedup** usually means that the baseline ran out of cache or memory bandwidth. Real, but explain it instead of celebrating it.
- **A log-log speedup plot hides losses.** Efficiency on a linear axis from 0 to 1 shows them.
- **Uneven factorisations**: a drop at 7 or 13 nodes often reflects the domain split and not the network. Report the decomposition used.
- **Turbo clocks** raise the few-core points. Compare with fully occupied nodes, or fix the frequency.
- **Neighbouring jobs** share the network. The spread between repeats is a result, so show it as error bars.
- **A slow code scales beautifully.** Report the absolute time or throughput with each efficiency figure, since optimising the kernel will lower the efficiency.

## Verify

- Repeat one middle point after the campaign; it falls within the error bars.
- Computed answers agree across node counts, checked against a tolerance. Scaling a wrong solver is easy.
- The three time components add up to the total within a few percent.
- Raw timings, job scripts, code revision and node lists are archived with the plot.

## References

- [HPC Wiki: scaling](https://hpc-wiki.info/hpc/Scaling)
- [Scientific Benchmarking of Parallel Computing Systems (Hoefler, Belli)](https://spcl.inf.ethz.ch/Publications/.pdf/hoefler-scientific-benchmarking.pdf)
